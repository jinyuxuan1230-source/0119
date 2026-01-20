"""
风力发电计算模块
处理风电数据和发电量计算
"""
import numpy as np
import pandas as pd
from scipy.interpolate import interp1d
from typing import Dict, List, Union, Tuple
from .profiles import TURBINE_SPECS
from keys import Cols

def calculate_hourly_wind_power(
    turbine_profile: pd.DataFrame,
    hourly_wind_speeds: np.ndarray,
    total_capacity: float,
    wind_discount_factor: float = 0.95
) -> np.ndarray:
    """
    根据风速数据和风机功率曲线估算每小时风力发电功率。

    Args:
        turbine_profile: Pandas DataFrame，包含 'wind_speed' 和 'power' 列。
                         'wind_speed' 是风速 (m/s)，'power' 是对应单台风机的功率输出。
                         假设 DataFrame 已按 'wind_speed' 升序排序。
                         'power' 的单位应与 'total_capacity' 一致 (例如 kW)。
        hourly_wind_speeds: NumPy 数组，包含每小时的风速数据 (m/s)。
        total_capacity: 风电场的总装机容量 (单位与 turbine_profile['power'] 一致)。
        wind_discount_factor: 风力发电的折扣因子，默认0.95。

    Returns:
        NumPy 数组，包含估算的每小时总风力发电功率。
    """
    # 确保profile按风速排序
    turbine_profile = turbine_profile.sort_values('wind_speed').reset_index(drop=True)

    # 1. 获取单台风机容量和功率曲线数据
    single_turbine_capacity = turbine_profile['power'].max()
    wind_speeds_profile = turbine_profile['wind_speed'].values
    power_profile = turbine_profile['power'].values

    # 处理单台容量为0或负数的情况
    if single_turbine_capacity <= 0:
        print("警告: 单台风机容量为零或负数，总输出将为零。")
        return np.zeros_like(hourly_wind_speeds)

    # 2. 计算等效风机数量
    num_turbines = total_capacity / single_turbine_capacity

    # 3. 创建单台风机的功率插值函数
    # 使用线性插值
    # bounds_error=False 允许处理超出曲线范围的风速
    # fill_value=(0.0, 0.0) 指定在曲线范围之外的风速下，功率输出为0 (模拟切入和切出)
    power_interpolator = interp1d(
        wind_speeds_profile,
        power_profile,
        kind='linear',
        bounds_error=False,
        fill_value=(0.0, 0.0)
    )
    
    # 4. 计算单台风机每小时功率
    single_turbine_hourly_power = power_interpolator(hourly_wind_speeds * wind_discount_factor)

    # 确保功率不为负 (除非原始profile明确包含负功率消耗)
    # 如果profile中最低功率值也大于等于0，则可以将负值钳制为0
    if power_profile.min() >= 0:
         single_turbine_hourly_power = np.maximum(0, single_turbine_hourly_power)

    # 5. 计算风电场总每小时功率
    total_hourly_power = single_turbine_hourly_power * num_turbines

    return total_hourly_power

def adjust_wind_speed_for_height(
    reference_wind_speed: Union[float, np.ndarray],
    reference_height: float,
    target_height: float,
    roughness_length: float = 0.1
) -> Union[float, np.ndarray]:
    """
    使用对数风切变模型，根据参考高度的风速计算目标高度的风速。

    参数:
        reference_wind_speed: 参考高度的风速(m/s)，可以是单个值或数组
        reference_height: 参考高度(m)
        target_height: 目标高度(m)
        roughness_length: 粗糙度长度(m)，默认0.1（适用于农田/草地）
                         - 水面: 0.0002
                         - 草地: 0.03-0.10
                         - 作物地: 0.1-0.25
                         - 城市/树林: 0.5-1.0

    返回:
        目标高度的风速(m/s)，与输入相同类型
    """
    # 对数风切变模型
    return reference_wind_speed * (
        np.log(target_height / roughness_length) / np.log(reference_height / roughness_length)
        )

def calculate_wind_farm_output(
    wind_data: pd.DataFrame,
    installed_wind_capacity: float,
    wind_discount_factor: float = 0.95,
    turbine_type: str = '10000kW',
    wind_speed_column: str = 'wind_speed',
    reference_height: float = 140.0,
    apply_losses: bool = True,
    loss_factor: float = 0.05,    
) -> pd.DataFrame:
    """
    计算风电场发电量，支持多种规格风机混合配置。
    
    参数:
        turbine_specs: 包含不同风机规格参数的字典
        wind_data: 风速数据DataFrame，包含时间和风速列
        installed_wind_capacity: 风电场总装机容量(kW)
        turbine_type: 风机类型
        wind_speed_column: 风速数据列名
        reference_height: 风速数据参考高度(m)，源数据已全部更新为140m高度数据
        apply_losses: 是否应用损耗因素
        loss_factor: 损耗因子，默认5%
        wind_discount_factor: 风力发电的折扣因子，默认0.95。
        
    返回:
        包含各种风机和总发电量的DataFrame
    """
    result_df = wind_data.copy()
    total_power = np.zeros(len(wind_data))
    if turbine_type not in TURBINE_SPECS:
        raise ValueError(f"风机类型 {turbine_type} 未在 TURBINE_SPECS 中定义")

    specs = TURBINE_SPECS[turbine_type]
    
    # 调整风速到风机轮毂高度
    adjusted_wind_speeds = adjust_wind_speed_for_height(
        wind_data[wind_speed_column].values,
        reference_height,
        specs["hub_height"]
    )
    
    # 如果有功率曲线数据，使用功率曲线计算
    if "power_curve" in specs:
        hourly_power = calculate_hourly_wind_power(
            specs["power_curve"],
            adjusted_wind_speeds,
            installed_wind_capacity,  # 原始数据已经为kW
            wind_discount_factor # 风力发电的折扣因子，默认0.95。
        )
    else:
        raise ValueError(f"风机类型 {turbine_type} 没有功率曲线数据")
    
    # 应用损耗
    if apply_losses:
        hourly_power *= (1 - loss_factor)

    # 添加总发电量, kW
    result_df[Cols.wind] = hourly_power
    
    return result_df 


def process_wind_data(wind_df):
    """
    处理风电数据，将2025年数据移至2005年，并补齐缺失月份
    
    参数:
    wind_df: 包含风速数据的DataFrame，需要有'date_time'和'wind_speed'列
    
    返回:
    处理后的DataFrame
    """
    import random
    import datetime
    import pandas as pd
    
    # 确保只保留需要的列
    wind_df = wind_df[['date_time', 'wind_speed']].copy()
    
    # 确保日期时间列是datetime类型
    if not pd.api.types.is_datetime64_any_dtype(wind_df['date_time']):
        wind_df['date_time'] = pd.to_datetime(wind_df['date_time'])
    
    # 复制DataFrame以避免修改原始数据
    processed_df = wind_df.copy()
    
    # 找出2025年的数据
    data_2025 = processed_df[processed_df['date_time'].dt.year == 2025].copy()
    
    if not data_2025.empty:
        # 将2025年的数据移至2005年
        data_2025['date_time'] = data_2025['date_time'].apply(
            lambda x: x.replace(year=x.year - 20)
        )
        
        # 从原始数据中删除2025年的数据
        processed_df = processed_df[processed_df['date_time'].dt.year != 2025]
        
        # 添加转换后的2025年数据
        processed_df = pd.concat([processed_df, data_2025])
    
    # 确定需要补齐的日期范围 (20年完整数据: 2005-01-01 到 2024-12-31)
    start_date = datetime.datetime(2005, 1, 1)
    end_date = datetime.datetime(2024, 12, 31, 23)  # 使用23点而不是23:59:59
    
    # 创建完整的日期范围（小时级别）
    full_date_range = pd.date_range(start=start_date, end=end_date, freq='H')
    
    # 创建一个新的完整DataFrame
    complete_df = pd.DataFrame({'date_time': full_date_range})
    
    # 将原始数据合并到完整的日期范围中
    complete_df = pd.merge(complete_df, processed_df, on='date_time', how='left')
    
    # 找出缺失的日期
    missing_dates = complete_df[complete_df['wind_speed'].isna()]['date_time']
    
    if len(missing_dates) > 0:
        print(f"需要补齐 {len(missing_dates)} 个小时的数据")
        
        # 按天分组缺失的日期
        missing_days = {}
        for date in missing_dates:
            day_key = date.strftime('%Y-%m-%d')
            if day_key not in missing_days:
                missing_days[day_key] = []
            missing_days[day_key].append(date)
        
        print(f"需要补齐 {len(missing_days)} 天的数据")
        
        # 获取有效数据的年份范围
        available_years = sorted(list(set(year for year in processed_df['date_time'].dt.year if 2006 <= year <= 2024)))
        
        # 对于每个缺失的日期，从2006-2024年间随机选择同一月份的一天进行填充
        for day, missing_hours in missing_days.items():
            day_date = datetime.datetime.strptime(day, '%Y-%m-%d')
            month = day_date.month
            day_of_month = day_date.day
            
            # 从可用年份中随机选择一个年份
            sample_years = [year for year in available_years if year != day_date.year]
            if not sample_years:
                sample_years = available_years
            
            sample_year = random.choice(sample_years)
            
            # 构建采样日期
            try:
                sample_date = datetime.datetime(sample_year, month, day_of_month)
            except ValueError:
                # 处理2月29日等特殊情况
                if month == 2 and day_of_month == 29:
                    sample_date = datetime.datetime(sample_year, 2, 28)
                else:
                    # 选择同月的另一天
                    sample_date = datetime.datetime(sample_year, month, 1)
            
            # 获取采样日期的所有小时数据
            sample_day_data = processed_df[
                (processed_df['date_time'].dt.year == sample_date.year) & 
                (processed_df['date_time'].dt.month == sample_date.month) & 
                (processed_df['date_time'].dt.day == sample_date.day)
            ]
            
            # 如果没有找到足够的样本数据，则尝试其他月份
            if len(sample_day_data) < 24:
                # 尝试其他月份
                for m in range(1, 13):
                    if m != month:
                        try:
                            sample_date = datetime.datetime(sample_year, m, day_of_month)
                        except ValueError:
                            # 处理月份天数不同的情况
                            if m == 2:
                                sample_date = datetime.datetime(sample_year, m, min(day_of_month, 28))
                            elif m in [4, 6, 9, 11]:
                                sample_date = datetime.datetime(sample_year, m, min(day_of_month, 30))
                            else:
                                sample_date = datetime.datetime(sample_year, m, day_of_month)
                        
                        sample_day_data = processed_df[
                            (processed_df['date_time'].dt.year == sample_date.year) & 
                            (processed_df['date_time'].dt.month == sample_date.month) & 
                            (processed_df['date_time'].dt.day == sample_date.day)
                        ]
                        
                        if len(sample_day_data) >= 24:
                            break
            
            # 如果找到了样本数据，用它填充缺失的小时
            if not sample_day_data.empty and len(sample_day_data) == 24:
                # 创建小时到风速的映射
                hour_to_wind_speed = {}
                for _, row in sample_day_data.iterrows():
                    hour_to_wind_speed[row['date_time'].hour] = row['wind_speed']
                
                # 填充缺失的小时
                for missing_date in missing_hours:
                    hour = missing_date.hour
                    if hour in hour_to_wind_speed:
                        # 在完整DataFrame中找到对应的行并填充
                        complete_df.loc[complete_df['date_time'] == missing_date, 'wind_speed'] = hour_to_wind_speed[hour]
            else:
                print(f"警告: 无法为 {day} 找到合适的样本数据")
    
    # 检查是否还有缺失值
    missing_count = complete_df['wind_speed'].isna().sum()
    if missing_count > 0:
        print(f"警告: 仍有 {missing_count} 个缺失值未填充")
        
        # 使用插值填充剩余的缺失值
        complete_df['wind_speed'] = complete_df['wind_speed'].interpolate(method='linear')
    
    return complete_df