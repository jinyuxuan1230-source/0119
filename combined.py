import os
import pandas as pd
import numpy as np
from keys import Cols
from .solar import calculate_pv_farm_output
from .wind import calculate_wind_farm_output

renewable_source_folder = '../data/renewable'

def truncate_df_wind_2005_2025(df_wind):
    """
    将df_wind的日期时间截断为2005-01-01到2025-01-01
    """
    if df_wind.iloc[0][Cols.date_time]>pd.to_datetime('2005-01-01'):
        df_2025 = df_wind.query(
            f"{Cols.date_time}>'2025-01-01'"
        )
        df_2025[Cols.date_time]=df_2025[Cols.date_time]-(pd.to_datetime('2025-01-01')-pd.to_datetime('2005-01-01'))
        df_wind = pd.concat(
            [
                df_2025,df_wind
            ]
        )
    return df_wind.query(
            f"{Cols.date_time}<='2025-01-01'"
        )


def merge_df_solar_wind(df_solar,df_wind):
    """
    将df_solar和df_wind合并，并截断日期时间为2005-01-01到2025-01-01
    """
    # Ensure monotonic unique timestamps before merge
    df_solar = df_solar.drop_duplicates(subset=[Cols.date_time], keep='first').sort_values(Cols.date_time)
    df_wind = df_wind.drop_duplicates(subset=[Cols.date_time], keep='first').sort_values(Cols.date_time)

    df_renewable = pd.merge(
        left=df_solar[[Cols.date_time,'solar_kwh_m2']],
        right=df_wind[[Cols.date_time,'wind_speed']],
        how='outer',
        on=Cols.date_time
    ).sort_values(Cols.date_time)

    df_renewable = df_renewable.drop_duplicates(subset=[Cols.date_time], keep='first')
    df_renewable = df_renewable.query(
        f"{Cols.date_time}<='2025-01-01'"
    ).ffill().bfill()
    return df_renewable
    
def merge_all_renewable_data(
    overwrite: bool = False,
):
    """
    合并所有可再生能源数据,并保存为renewable.csv
    """
    source_folder = '../data/renewable'
    folder_list = os.listdir(source_folder)
    for folder in folder_list:
        cur_folder = os.path.join(source_folder, folder)
        if os.path.isdir(cur_folder):
            print(folder,end=' ')
            file_list = os.listdir(cur_folder)
            if 'renewable.csv' in file_list and not overwrite:
                print('已包含合并后可再生能源')
                continue
            else:
                try:
                    df_solar = pd.read_csv(os.path.join(cur_folder, 'solar.csv'))
                    df_wind = pd.read_csv(os.path.join(cur_folder, 'wind.csv'))
                    df_wind[Cols.date_time] = pd.to_datetime(df_wind[Cols.date_time])
                    df_solar[Cols.date_time] = pd.to_datetime(df_solar.rename(
                            columns={
                                'datetime':Cols.date_time,
                            }
                        )[Cols.date_time])
                    # Use shift-difference for hourly values, but keep original at hour 0
                    hour_of_day = df_solar[Cols.date_time].dt.hour
                    diff_val = (df_solar['solar_kwh_m2'].shift(-1) - df_solar['solar_kwh_m2']).fillna(0).clip(0)
                    df_solar['solar_kwh_m2'] = np.where(hour_of_day == 0, df_solar['solar_kwh_m2'], diff_val)
                    # Replace hour==0 with the mean of previous and next values when available
                    prev_val = df_solar['solar_kwh_m2'].shift(1)
                    next_val = df_solar['solar_kwh_m2'].shift(-1)
                    replace_mask = (hour_of_day == 0) & prev_val.notna() & next_val.notna()
                    df_solar.loc[replace_mask, 'solar_kwh_m2'] = (prev_val[replace_mask] + next_val[replace_mask]) / 2
                    # Remove duplicate timestamps to ensure unique time index for merging
                    df_solar = df_solar.drop_duplicates(subset=[Cols.date_time], keep='first')
                    df_wind = truncate_df_wind_2005_2025(df_wind)
                    df_renewable = merge_df_solar_wind(
                        df_solar,
                        df_wind
                    )
                    df_renewable.to_csv(
                        os.path.join(cur_folder, 'renewable.csv'),
                        index=False
                    )
                except Exception as e:
                    print(e)
            print('')
            


def get_renewable_location_list(
    verbose: bool = False
):
    """
    获取所有风光数据地点，返回地点列表
    """
    
    if not os.path.exists(renewable_source_folder):
        if verbose:
            print('找不到风光数据文件夹')
        return []
    location_list = os.listdir(renewable_source_folder)
    if verbose:
        print('包含下列地点')

    for location in location_list:
        cur = '- '+location
        for file in os.listdir(
            os.path.join(
                renewable_source_folder, 
                location
            )
        ):
            if 'wind' in file:
                cur += ' - 风电'
            elif 'solar' in file:
                cur += ' - 光伏'
        if verbose:
            print(cur)
    
    return location_list

def load_location_renewable_data(
    location_name: str,    
):
    """
    加载指定地点的合并后的可再生能源数据,返回数据
    """
    location_list = get_renewable_location_list()
    if location_name not in location_list:
        raise KeyError(f'找不到地点: {location_name}, 目前包含的地点有: {location_list}')
    
    location_folder = os.path.join(
        renewable_source_folder, 
        location_name
    )
    try:
        df_renewable = pd.read_csv(os.path.join(location_folder, 'renewable.csv'))
    except Exception as e:
        raise FileNotFoundError(f'找不到合并后的可再生能源数据: {e}')
    df_renewable[Cols.date_time] = pd.to_datetime(df_renewable[Cols.date_time])
    return df_renewable


def get_time_diff_year(
    df,
    time_col = Cols.date_time
):
    """
    计算数据的时间差，返回时间差的天数除以365，得到年数
    
    参数:
        df: 数据DataFrame
        time_col: 时间列名
        
    返回:
        时间差的天数除以365，得到年数
    """
    df = df.copy()
    time_diff = df[time_col].iloc[0]-df[time_col].iloc[-1]
    return abs(time_diff.days/365)

def calculate_renewable_combined_output(
    df_renewable,
    installed_solar_capacity=0,
    installed_wind_capacity=0,
    wind_discount_factor=0.95,
    pv_discount_factor=1.05,
    pv_degradation_rate: float = 0.006,
    wind_degradation_rate: float = 0.003,
    turbine_type='10000kW',
    wind_speed_column='wind_speed',
    reference_height=140.0,
    apply_losses=True,
    loss_factor=0.05,
    dc_ac_ratio=1.3,
    pv:str = 'Longi_HPBC',
    irradiance_column: str = 'solar_kwh_m2',

):
    """
    计算可再生能源的联合输出，并按年应用设备性能衰减
    
    参数:
        df_renewable: 可再生能源数据DataFrame
        installed_solar_capacity: 光伏装机容量
        installed_wind_capacity: 风电装机容量
        wind_discount_factor: 风电折扣因子
        pv_discount_factor: 光伏折扣因子
        turbine_type: 风机类型
        wind_speed_column: 风速列名
        reference_height: 风机参考高度
        apply_losses: 是否应用损耗
        loss_factor: 损耗因子
        dc_ac_ratio: 直流/交流变压器比例
        pv: 光伏制造商
        irradiance_column: 辐照度列名
        pv_degradation_rate: 光伏年性能衰减率，单位为小数（例如 0.005 表示 0.5%/年）
        wind_degradation_rate: 风电年性能衰减率，单位为小数（例如 0.01 表示 1%/年）
        
    返回:
        可再生能源的联合输出DataFrame
    
    说明:
        - 衰减按年整年计，从基准年（数据中的第一年）开始计数：
            years_since_base = 当前年份 - 基准年。
          第一年的 years_since_base=0，不发生衰减；
          第二年起每小时发电乘以 (1 - rate * years_since_base)。
        - 衰减因子下限裁剪为 0，避免出现负系数。
    """
    df_renewable = calculate_pv_farm_output(
        df_renewable,
        installed_solar_capacity=installed_solar_capacity,
        dc_ac_ratio=dc_ac_ratio,
        pv_discount_factor=pv_discount_factor,
        apply_losses=apply_losses,
        loss_factor=loss_factor,    
        pv=pv,
        irradiance_column=irradiance_column,
    )
    df_renewable = calculate_wind_farm_output(
        wind_data=df_renewable,
        installed_wind_capacity=installed_wind_capacity,
        turbine_type=turbine_type,
        wind_speed_column=wind_speed_column,
        reference_height=reference_height,
        apply_losses=apply_losses,
        loss_factor=loss_factor,
        wind_discount_factor=wind_discount_factor
    )
    # 按年应用性能衰减（从第二年开始）。以数据第一年为基准年。
    base_year = df_renewable[Cols.date_time].dt.year.min()
    years_since_base = df_renewable[Cols.date_time].dt.year - base_year
    if pv_degradation_rate != 0.0:
        pv_factor = np.maximum(0.0, 1.0 - pv_degradation_rate * years_since_base)
        df_renewable[Cols.solar] = df_renewable[Cols.solar] * pv_factor
    if wind_degradation_rate != 0.0:
        wind_factor = np.maximum(0.0, 1.0 - wind_degradation_rate * years_since_base)
        df_renewable[Cols.wind] = df_renewable[Cols.wind] * wind_factor
    df_renewable[Cols.renewable] = df_renewable[Cols.solar]+df_renewable[Cols.wind]
    return df_renewable[[Cols.date_time,Cols.solar,Cols.wind,Cols.renewable]]

def analyze_renewable_hour_total(
    df_renewable,
    installed_solar_capacity,
    installed_wind_capacity,
):
    """
    分析可再生能源整体的小时数情况
    
    """
    years = get_time_diff_year(df_renewable)
    if not installed_solar_capacity<=0:
        hour_solar = df_renewable[Cols.solar].sum()/installed_solar_capacity/years
    else:
        hour_solar = 0
    if not installed_wind_capacity<=0:
        hour_wind = df_renewable[Cols.wind].sum()/installed_wind_capacity/years
    else:
        hour_wind = 0
    hour_renewable = df_renewable[Cols.renewable].sum()/(
        installed_solar_capacity+installed_wind_capacity
        )/years
    return float(hour_solar),float(hour_wind),float(hour_renewable)


def analyze_renewable_hour_by_year(
    df_renewable,
    installed_solar_capacity,
    installed_wind_capacity,
):
    """
    分析可再生能源年小时数情况
    Input:
        df_renewable: 可再生能源数据
        installed_solar_capacity: 光伏装机容量,kW
        installed_wind_capacity: 风电装机容量,kW
    Output:
        df_renewable_year: 可再生能源年小时数数据
    """
    df_renewable[Cols.year ] = df_renewable[Cols.date_time].apply(
        lambda x: int(x.year)
    )
    df_renewable_year = df_renewable.groupby(
        Cols.year
    )[
        [Cols.solar,Cols.wind,Cols.renewable]
    ].sum().reset_index()
    if installed_solar_capacity>0:  
        df_renewable_year[Cols.solar] = df_renewable_year[Cols.solar]/installed_solar_capacity
    if installed_wind_capacity>0:
        df_renewable_year[Cols.wind] = df_renewable_year[Cols.wind]/installed_wind_capacity

    df_renewable_year[Cols.renewable] = df_renewable_year[Cols.renewable]/(
        installed_solar_capacity+installed_wind_capacity
    )
    df_renewable_year = df_renewable_year.loc[
        df_renewable_year[
            [Cols.solar,Cols.wind,Cols.renewable]
        ].sum(axis=1)>0
    ]
    return df_renewable_year

def analyze_renewable_hour_by_month(
    df_renewable,
    installed_solar_capacity,
    installed_wind_capacity
):
    """
    计算多年期按月的平均等效满发小时（光伏/风电/合计）。

    步骤:
        1) 从 `Cols.date_time` 提取月份与年份，保证存在 `Cols.year`。
        2) 先按 年-月 聚合求和，得到每年每月的发电量（kWh 或功率积分结果）。
        3) 再按 月 聚合取平均，得到跨年的“月平均”发电量。
        4) 依据装机容量换算为等效满发小时：
           - 光伏: 除以 `installed_solar_capacity`
           - 风电: 除以 `installed_wind_capacity`
           - 合计: 除以两者之和

    参数:
        df_renewable: 含 `Cols.date_time`, `Cols.solar`, `Cols.wind`, `Cols.renewable` 的 DataFrame。
        installed_solar_capacity: 光伏装机容量 (kW)，用于小时换算。
        installed_wind_capacity: 风电装机容量 (kW)，用于小时换算。

    返回:
        DataFrame，索引为 `Cols.month`（1-12），列包含月平均等效满发小时
        `Cols.solar`, `Cols.wind`, `Cols.renewable`。
    """
    # 提取月份与年份信息
    df_renewable[Cols.month] = df_renewable[Cols.date_time].dt.month
    if not Cols.year in df_renewable:
        df_renewable[Cols.year] = df_renewable[Cols.date_time].dt.year

    # 第一步：按年-月聚合（求和），得到每年每月的总量
    df_renewable_month = df_renewable.groupby(
        [Cols.year,Cols.month]
    )[
        [Cols.solar,Cols.wind,Cols.renewable]
    ].sum().reset_index()

    # 第二步：按月聚合（求跨年平均），得到各月的平均量
    df_renewable_month = df_renewable_month.groupby(
        by = Cols.month
    )[
        [Cols.solar,Cols.wind,Cols.renewable]
    ].mean().reset_index()

    # 第三步：换算为等效满发小时（按装机容量归一）
    if installed_solar_capacity >0:
        df_renewable_month[Cols.solar] /= installed_solar_capacity
    if installed_wind_capacity > 0:
        df_renewable_month[Cols.wind] /= installed_wind_capacity
    df_renewable_month[Cols.renewable] /= (installed_solar_capacity+installed_wind_capacity)

    return df_renewable_month


def aggregate_renewable_by_hours(
    df_renewable: pd.DataFrame,
    window_hours: int,
    time_col: str = Cols.date_time,
    require_full_window: bool = True,
):
    """
    将可再生能源逐时数据按“每 N 小时”进行聚合求和，用于连续工作特性分析。

    English summary
    - Aggregate hourly time-series into non-overlapping N-hour windows via resample,
      summing `Cols.solar`, `Cols.wind`, `Cols.renewable` within each window.

    参数
    - df_renewable: DataFrame，包含列 [time_col, Cols.solar, Cols.wind, Cols.renewable]
    - window_hours: int，每个聚合窗口的小时数（例如 4 表示每 4 小时聚合一次）
    - time_col: str，时间列名，默认 `Cols.date_time`
    - require_full_window: bool，是否仅保留“包含满 window_hours 条记录”的窗口
      （用于确保每个窗口的时间覆盖完整，默认 True）

    返回
    - DataFrame：包含窗口起始时间列 `time_col` 与三项聚合列
      [Cols.solar, Cols.wind, Cols.renewable] 的“按窗口求和”结果。

    Notes
    - 采用左闭右开窗口（label='left', closed='left'），窗口时间戳为窗口起点。
    - 若原始时间序列存在缺测，则设置 `require_full_window=True` 可过滤掉不完整窗口。
    """
    if not isinstance(window_hours, int) or window_hours <= 0:
        raise ValueError("window_hours must be a positive integer")

    df = df_renewable.copy()
    if not np.issubdtype(df[time_col].dtype, np.datetime64):
        df[time_col] = pd.to_datetime(df[time_col])

    df = df.sort_values(time_col)
    df = df.set_index(time_col)

    # 需要聚合的列
    cols = [Cols.solar, Cols.wind, Cols.renewable]
    missing = [c for c in cols if c not in df.columns]
    if missing:
        raise KeyError(f"Missing required columns: {missing}")

    rule = f"{window_hours}H"

    # 聚合求和
    agg_sum = df[cols].resample(rule, label='left', closed='left').sum()

    if require_full_window:
        # 仅保留“记录条数==window_hours”的窗口
        counts = df[cols[0]].resample(rule, label='left', closed='left').count()
        mask_full = counts == window_hours
        agg_sum = agg_sum.loc[mask_full]

    # 返回为普通列形式
    out = agg_sum.reset_index().rename(columns={time_col: Cols.date_time})
    return out


def assess_continuity_with_storage(
    df_renewable: pd.DataFrame,    
    load: pd.DataFrame | pd.Series | int | float | np.integer | np.floating,
    value_col: str = Cols.renewable,
    load_col: str = 'load_kw',
    time_col: str = Cols.date_time,
    slot_hours: int = 1,
    require_full_window: bool = True,
    storage_slots: int | None = None,
    storage_power_hours: float | None = None,
    storage_cover_multiplier: float | None = None,
    rules: list | None = None,
):
    """
    基于“可再生供给 vs 负荷”的连续稳定性判定（考虑储能覆盖能力）。

    English summary
    - Resample supply and load into non-overlapping `slot_hours` windows.
    - Compute coverage ratio r = supply / load per slot (load<=0 → r=1)。
    - Apply storage-aware multi-threshold rules. Each rule is:
      {duration_slots, below_ratio, severity, name} and flags slots that are
      part of a run of length >= duration_slots with r < below_ratio.

    参数
    - df_renewable: DataFrame，包含 [time_col, Cols.renewable]（以及可选 Cols.solar, Cols.wind）。
    - load: 支持以下多种形式：
        1) DataFrame：需含 [time_col, load_col]
        2) Series：索引为 datetime
        3) 常数（int/float）：表示全天恒定负荷（按小时）
        4) 长度为 24 的 array/list：表示 0-23 点每小时负荷，将按天循环生成
    - load_col: 负荷列名（当 load 为 DataFrame 时使用）。
    - time_col: 时间列名，默认 `Cols.date_time`。
    - slot_hours: 聚合窗口小时数（例如 1、2、4 等）。
    - require_full_window: 是否仅保留满窗口（避免尾部不完整窗口）。
    - storage_slots: int，储能可覆盖的“聚合槽”数量（推荐）。
        例如 slot_hours=2 且 storage_slots=1 → 储能可覆盖 2 小时。
        若提供本参数，将作为默认规则的基准。
    - storage_power_hours / storage_cover_multiplier: 旧版参数（兼容）。
        若未提供 storage_slots，将按 cover_h = ceil(storage_power_hours * storage_cover_multiplier)
        再换算为 slot 数：cover_slots = ceil(cover_h / slot_hours)。
    - rules: 可选自定义规则列表，每条形如：
        {
          'name': 'stability50',
          'duration_slots': 4,
          'below_ratio': 0.50,
          'severity': 'instability'  # 或 'interruption'
        }
      若为 None，则按示例自动生成：
        - 稳定性：连续 2×cover_slots 槽 r<0.50；连续 3×cover_slots 槽 r<0.66
        - 中断：连续 2×cover_slots 槽 r<0.25

    返回
    - DataFrame：按 `slot_hours` 聚合后的序列，包含列：
        [Cols.date_time, 'supply', 'load', 'coverage_ratio', 'coverage_pct',
         'shortfall', 'rule_*'... , 'continuity_risk', 'interruption_risk']
    - dict：各规则命中统计（覆盖率、最长连续段等）。
    关键列含义
    - supply: 当前槽的可再生供给量（同一时间内的发电量或能量）
    - load: 当前槽的需求量
    - shortfall: max(0, load - supply)，需求未被满足的缺口量
    - coverage_ratio: supply / load（load<=0 视作 1）
    - coverage_pct: min(coverage_ratio,1) × 100%
    - rule_*: 各条规则是否命中的布尔标记（槽处于满足该规则的连续低覆盖段内）
    - continuity_risk: 所有 instability 规则的并集标记
    - interruption_risk: 所有 interruption 规则的并集标记

    输出关键列说明
        supply: 当前槽可再生供给量
        load: 当前槽需求量
        shortfall: max(0, load - supply)，需求未满足缺口
        coverage_ratio: supply / load（当 load<=0 视作 1）
        coverage_pct: min(coverage_ratio,1) × 100%
        rule_: 各规则是否命中（该槽位处在满足该规则的连续低覆盖段内）
        continuity_risk: 所有 instability 规则的并集（连续稳定性受影响）
        interruption_risk: 所有 interruption 规则的并集（存在中断运行风险）
    规则默认值与您的表述对齐
        stability_50: 连续 2×storage_slots 槽 coverage<50%
        stability_66: 连续 3×storage_slots 槽 coverage<66%
        interruption_25: 连续 2×storage_slots 槽 coverage<25%
    stats返回内容
        below_ratio: 判定阈值。单个槽位的供给覆盖率 r = supply/load 若小于 0.25，则该槽“低于25%”。
        duration_slots: 连续性要求（槽数）。必须连续至少 48 个槽都低于 25% 才触发该规则的命中。
        threshold_share_of_slots: 全时段内“低于25%”的槽位占比（不要求连续）。这里约 14.47% 的槽位 r<0.25。
        longest_run_slots: 全时段内“连续低于25%”的最长段长度（槽数）。这里最长连续段为 24 个槽。
        rule_share_of_slots: 满足“连续性要求”的槽位占比（被该规则标记为命中的所有槽 / 总槽数）。
        num_rule_runs: 满足“连续性要求”的连续段出现次数（段数）。
        解读提示：
        若 longest_run_slots ≥ duration_slots，则至少存在一段满足该规则（会在 out['interruption_25'] 中标记 True）。
        换算小时：任一“槽数” × slot_hours 即为小时数（例如 48 槽、slot_hours=2h → 96 小时）。
    """
    if slot_hours <= 0:
        raise ValueError('slot_hours must be positive')

    # 统一 supply DataFrame
    s = df_renewable[[time_col, value_col]].copy()
    if not np.issubdtype(s[time_col].dtype, np.datetime64):
        s[time_col] = pd.to_datetime(s[time_col])
    s = s.sort_values(time_col).set_index(time_col)

    # 统一 load 到 DataFrame，时间索引对齐；支持常数或 24h 轮换曲线
    if isinstance(load, pd.Series):
        ldf = load.copy()
        if not np.issubdtype(ldf.index.dtype, np.datetime64):
            ldf.index = pd.to_datetime(ldf.index)
        ldf = ldf.sort_index().to_frame(load_col)
    elif isinstance(load, pd.DataFrame):
        ldf = load[[time_col, load_col]].copy()
        if not np.issubdtype(ldf[time_col].dtype, np.datetime64):
            ldf[time_col] = pd.to_datetime(ldf[time_col])
        ldf = ldf.sort_values(time_col).set_index(time_col)
    else:
        # 常数或 24 元素数组/列表
        if isinstance(load, (int, float, np.integer, np.floating)):
            vals = np.full(shape=len(s.index), fill_value=float(load), dtype=float)
        else:
            arr = np.asarray(load, dtype=float)
            if arr.shape[0] != 24:
                raise ValueError('When load is array-like, it must have length 24 for 24 hours')
            hours = s.index.hour
            vals = arr[hours]
        ldf = pd.DataFrame({load_col: vals}, index=s.index)

    # 合并并按 slot 聚合
    df = s.join(ldf, how='inner')
    rule_str = f"{slot_hours}H"
    agg = df[[value_col, load_col]].resample(rule_str, label='left', closed='left').sum()
    if require_full_window:
        counts = df[load_col].resample(rule_str, label='left', closed='left').count()
        agg = agg.loc[counts == slot_hours]

    # 基本指标
    supply = agg[value_col].rename('supply')
    demand = agg[load_col].rename('load')
    # coverage ratio，负荷<=0 视为覆盖完全
    with np.errstate(divide='ignore', invalid='ignore'):
        ratio = np.where(demand.values > 0, supply.values / demand.values, 1.0)
    ratio = pd.Series(ratio, index=agg.index, name='coverage_ratio').clip(lower=0)
    coverage_pct = ratio.clip(upper=1.0) * 100.0
    shortfall = (demand - supply).clip(lower=0).rename('shortfall')

    out = pd.concat([supply, demand, ratio, coverage_pct.rename('coverage_pct'), shortfall], axis=1)
    out = out.reset_index().rename(columns={out.index.name if out.index.name else 'index': Cols.date_time, 'index': Cols.date_time})
    out = out.rename(columns={out.columns[0]: Cols.date_time})

    # 生成默认规则（基于储能可覆盖的槽数）
    if rules is None:
        if storage_slots is None:
            # 兼容旧版小时参数：cover_h -> 再换算为槽
            if storage_power_hours is None:
                storage_power_hours = 1.0
            if storage_cover_multiplier is None:
                storage_cover_multiplier = 2.0
            cover_h = max(1, int(np.ceil(storage_power_hours * storage_cover_multiplier)))
            cover_slots = max(1, int(np.ceil(cover_h / slot_hours)))
        else:
            cover_slots = max(1, int(storage_slots))

        rules = [
            {'name': 'stability_50', 'duration_slots': 2*cover_slots, 'below_ratio': 0.50, 'severity': 'instability'},
            {'name': 'stability_66', 'duration_slots': 3*cover_slots, 'below_ratio': 2/3, 'severity': 'instability'},
            {'name': 'interruption_25', 'duration_slots': 2*cover_slots, 'below_ratio': 0.25, 'severity': 'interruption'},
        ]

    # 记录统计
    stats: dict[str, dict] = {}

    # 帮助函数：标记连续段
    def _mark_runs(idx: pd.Index, cond: pd.Series, min_len_slots: int) -> pd.Series:
        if cond.empty:
            return cond
        grp = (cond != cond.shift(1)).cumsum()
        run_len = cond.groupby(grp).transform('sum')
        return (cond) & (run_len >= min_len_slots)

    # 针对每条规则计算命中
    dt_index = pd.to_datetime(out[Cols.date_time])
    sr_ratio = pd.Series(out['coverage_ratio'].values, index=dt_index)

    continuity_any = pd.Series(False, index=dt_index)
    interruption_any = pd.Series(False, index=dt_index)

    for rule in rules:
        name = rule.get('name', 'rule')
        thr = float(rule['below_ratio'])
        dur_slots = int(rule.get('duration_slots')) if 'duration_slots' in rule else int(np.ceil(float(rule['duration_hours']) / slot_hours))
        severity = rule.get('severity', 'instability')
        min_slots = max(1, int(dur_slots))

        cond = (sr_ratio < thr)
        flagged = _mark_runs(sr_ratio.index, cond, min_slots)

        out[name] = flagged.values

        # 汇总统计
        grp = (cond != cond.shift(1)).cumsum()
        lengths = cond.groupby(grp).sum()
        is_true_group = cond.groupby(grp).first()  # True 段标识
        longest = int(lengths[is_true_group].max()) if cond.any() else 0
        coverage = float(cond.mean())  # 所有 r < thr 的占比（不要求连续）
        # 满足“连续性要求”的段（长度 ≥ min_slots 且为 True 段）
        qualifying_groups = is_true_group & (lengths >= min_slots)
        num_rule_runs = int(qualifying_groups.sum())
        rule_share = float(flagged.mean())  # 被规则命中的槽占比
        stats[name] = {
            'below_ratio': thr,
            'threshold_share_of_slots': coverage,
            'duration_slots': min_slots,            
            'longest_run_slots': longest,
            'rule_share_of_slots': rule_share,
            'num_rule_runs': num_rule_runs,
        }

        if severity == 'instability':
            continuity_any = continuity_any | flagged
        elif severity == 'interruption':
            interruption_any = interruption_any | flagged

    out['continuity_risk'] = continuity_any.values
    out['interruption_risk'] = interruption_any.values

    return out, stats