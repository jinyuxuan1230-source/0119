import pandas as pd
import os
from keys import Cols
# 导入你的计算模块
from Renewable.combined import calculate_renewable_combined_output

def main():
    # ==========================
    # 1. 配置参数
    # ==========================
    # 输入文件路径 
    # 获取脚本所在的目录 (即 src 目录)
    script_dir = os.path.dirname(os.path.abspath(__file__))
    
    # 拼接出 CSV 文件的绝对路径
    input_csv_path = os.path.join(script_dir, 'Renewable', 'renewable.csv')
    output_csv_path = os.path.join(script_dir, 'final_renewable_series.csv')

    # 设定装机容量 (单位: kW)
    WIND_CAPACITY_KW = 100000  # 假设 100 MW
    SOLAR_CAPACITY_KW = 50000  # 假设 50 MW
    
    # 设定风速测量高度 (非常重要!)
    # 如果你的风速是地面10m数据，填10.0；如果是轮毂高度，填对应高度。
    # 这里默认假设为140m，如果不确定，请检查数据来源。
    WIND_REF_HEIGHT = 140.0 

    # ==========================
    # 2. 读取数据
    # ==========================
    print(f"正在读取文件: {input_csv_path}")
    
    # 读取CSV。注意：如果你的文件是用空格或制表符分隔的，
    # 需要将 sep=',' 改为 sep='\s+' 或 sep='\t'
    # 这里的 names参数 确保列名与你的数据一致，header=0 表示第一行是表头
    df = pd.read_csv(input_csv_path)

    # 打印前几行检查
    print("数据预览:")
    print(df.head())

    # 转换时间列
    # 你的数据格式是 '2005/1/1 0:00'，pd.to_datetime 通常能自动识别
    df[Cols.date_time] = pd.to_datetime(df['date_time'])

    # ==========================
    # 3. 计算功率
    # ==========================
    print("正在计算功率输出...")
    
    # 调用核心计算函数
    df_result = calculate_renewable_combined_output(
        df_renewable=df,
        installed_solar_capacity=SOLAR_CAPACITY_KW,
        installed_wind_capacity=WIND_CAPACITY_KW,
        # 指定你的CSV中对应的列名
        wind_speed_column='wind_speed',   # 你的CSV列名
        irradiance_column='solar_kwh_m2', # 你的CSV列名
        # 设备参数
        turbine_type='10000kW',           #
        pv='Longi_HPBC',                  #
        reference_height=WIND_REF_HEIGHT,
        # 衰减率设置
        pv_degradation_rate=0.006,
        wind_degradation_rate=0.003
    )

    # ==========================
    # 4. 导出结果
    # ==========================
    # 提取时间列和总功率列 (Cols.renewable)
    final_output = df_result[[Cols.date_time, Cols.renewable]]
    
    print(f"正在保存结果至: {output_csv_path}")
    final_output.to_csv(output_csv_path, index=False)
    print("完成！")

if __name__ == "__main__":
    main()