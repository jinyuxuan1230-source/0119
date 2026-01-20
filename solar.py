import os
import json
import time
import pandas as pd
import numpy as np
from datetime import datetime
from typing import Dict, List, Tuple, Optional, Union
from .profiles import PV_SPECS
from keys import Cols

def calculate_pv_power_output(
    hourly_irradiance: float,
    installed_solar_capacity: float,
    dc_ac_ratio: float = 1.3,
    panel_efficiency: float = 0.254,
    performance_ratio: float = 0.85,
    reference_irradiance: float = 1.0,
    pv_discount_factor: float = 1.05
) -> float:
    """
    计算光伏电站每小时发电量
    
    参数:
        hourly_irradiance: 每小时太阳辐照度(kWh/m²)
        installed_solar_capacity: 直流侧装机容量，单位kW
        dc_ac_ratio: 直流/交流转换系数，默认1.3
        panel_efficiency: 光伏组件效率，默认0.254
        performance_ratio: 性能系数，默认0.85
        reference_irradiance: 参考辐照度，默认1.0 kW/m²

    返回:
        光伏电站每小时发电量，单位kW
    """
    # 计算交流侧装机容量
    installed_capacity_ac = installed_solar_capacity / dc_ac_ratio
    
    # 计算理论输出功率
    theoretical_output = (hourly_irradiance / reference_irradiance) * installed_solar_capacity * performance_ratio * pv_discount_factor

    # 限制输出不超过交流侧容量
    return np.minimum(theoretical_output, installed_capacity_ac)

def calculate_pv_farm_output(
    solar_data: pd.DataFrame,
    installed_solar_capacity: float,
    dc_ac_ratio: float = 1.3,
    pv_discount_factor: float = 1.05,
    pv:str = 'Longi_HPBC',
    irradiance_column: str = 'solar_kwh_m2',
    apply_losses: bool = True,
    loss_factor: float = 0.05,    
) -> pd.DataFrame:
    """
    计算光伏电站发电量
    
    参数:
        solar_data: 辐照度数据DataFrame，包含时间和辐照度列
        installed_solar_capacity: 直流侧装机容量(kW)
        pv: 光伏制造商，应当符合profiles.py中的定义
        irradiance_column: 辐照度数据列名
        apply_losses: 是否应用损耗因素
        loss_factor: 损耗因子，默认5%，这里应该也在最终的计算中考虑
        
    返回:
        包含发电量的DataFrame
    """
    try:
        pv_params = PV_SPECS[pv]
    except KeyError:
        raise ValueError(f"光伏型号 {pv} 未在 PV_SPECS 中定义")
    result_df = solar_data.copy()
    
    # 计算光伏功率输出
    pv_output = np.array([
        calculate_pv_power_output(
            irrad,
            installed_solar_capacity,
            dc_ac_ratio,
            pv_params["panel_efficiency"],
            pv_params["performance_ratio"],
            pv_params["reference_irradiance"],
            pv_discount_factor
        ) for irrad in solar_data[irradiance_column].values
    ])
    
    # 应用损耗
    if apply_losses:
        pv_output *= (1 - loss_factor)
    
    # 添加到结果DataFrame
    result_df[Cols.solar] = pv_output
    result_df[Cols.solar] = result_df[Cols.solar].clip(0)
    return result_df