"""
风机和光伏设备性能配置文件
包含标准风机功率曲线和光伏组件参数
"""
import numpy as np
import pandas as pd

# 4.2MW风机功率曲线，这里采用远景能源的风机数据
turbine_profile_4200kW = pd.DataFrame(
    {
        'wind_speed': np.arange(3, 26, 0.5),
        'power': np.array(
            [
                58, 127, 217, 329, 474, 655, 882, 1150, 1451, 1793,
                2184, 2619, 3109, 3657, 4195, 4200, 4200, 4200, 4200, 4200,
                4200, 4200, 4200, 4200, 4200, 4200, 4200, 4200, 4200, 4200,
                4200, 4200, 4200, 4200, 4200, 4130, 4060, 3990, 3920, 3850,
                3780, 3710, 3640, 3570, 3500, 0
            ]
        )
    }
)

# 9MW风机功率曲线，这里采用W2E能源的风机数据
turbine_profile_9000kW = pd.DataFrame(
    {
        'wind_speed': np.array(
            [
                0,2.5,3,4,5,6,7,8,9,10,11,12,13,14,15,25,25.5
            ]
        ),
        'power': np.array(
            [
                0,0,147,534,1154,2070,3318,4800,6380,7708,8503,8902,9000,9000,9000,9000,0
            ]
        )
    }
)

# 10MW风机功率曲线，这里采用金风的风机数据
turbine_profile_10000kW = pd.DataFrame(
    {
        'wind_speed': np.array(
            [0,2.5,3.0,3.5,4.0,4.5,5.0,5.5,6.0,6.5,7.0,7.5,8.0,8.5,9.0,9.5,10.0,10.5,11.0,11.5,12.0,12.5,13.0,13.5,14.0,14.5,15.0,15.5,16.0,16.5,17.0,17.5,18.0,18.5,19.0,19.5,20.0,20.5,21.0,21.5,22.0,22.5,23.0,25,25.5]
        ),
        'power': np.array(
            [0,0,160,411,746,1134,1559,2074,2693,3424,4278,5246,6277,7257,8137,8857,9424,9814,10000,10000,10000,10000,10000,10000,10000,10000,10000,10000,10000,10000,10000,10000,10000,10000,10000,10000,10000,9750,9500,9250,9000,8750,8500,8000,0]
        )
    }
)

# 不同规格风机配置
TURBINE_SPECS = {
    "4200kW": {
        "model": "Envision 4.2MW",
        "capacity": 4200,  # 单机容量(kW)
        "hub_height": 90,  # 轮毂高度(m)
        "rotor_diameter": 136,  # 叶轮直径(m)
        "cut_in_speed": 3.0,  # 切入风速(m/s)
        "cut_out_speed": 25.0,  # 切出风速(m/s)
        "rated_speed": 10.5,  # 额定风速(m/s)
        "epc_cost": 4.5,  # 元/W
        "residual_value_rate": 0.05,  # 残值率
        "power_curve": turbine_profile_4200kW
    },
    "9000kW": {
        "model": "W2E 9MW",
        "capacity": 9000,  # 单机容量(kW)
        "hub_height": 140,  # 轮毂高度(m)
        "rotor_diameter": 215,  # 叶轮直径(m)
        "cut_in_speed": 3.0,  # 切入风速(m/s)
        "cut_out_speed": 25.0,  # 切出风速(m/s)
        "rated_speed": 13.0,  # 额定风速(m/s)
        "epc_cost": 4.0,  # 元/W
        "residual_value_rate": 0.05,  # 残值率
        "power_curve": turbine_profile_9000kW
    },
    "10000kW": {
        "model": "Goldwind 10MW",
        "capacity": 10000,  # 单机容量(kW)
        "hub_height": 150,  # 轮毂高度(m)
        "rotor_diameter": 230,  # 叶轮直径(m)
        "cut_in_speed": 3.0,  # 切入风速(m/s)
        "cut_out_speed": 25.0,  # 切出风速(m/s)
        "rated_speed": 11.0,  # 额定风速(m/s)
        "epc_cost": 4.0,  # 元/W
        "residual_value_rate": 0.05,  # 残值率
        "power_curve": turbine_profile_10000kW
    }
}

# 光伏组件参数
PV_SPECS = {
    "Longi_HPBC": {
        "panel_efficiency": 0.254,  # 组件效率
        "performance_ratio": 0.85,  # 性能系数
        "dc_ac_ratio": 1.3,  # 直流/交流转换系数
        "reference_irradiance": 1.0,  # 参考辐照度(kW/m²)
        "epc_cost": 2.5,  # 元/W
        "residual_value_rate": 0.0  # 残值率为0
    }
}
