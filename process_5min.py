import pandas as pd
import numpy as np
import os
from keys import Cols

def add_sine_wave_noise(
    series: pd.Series, 
    interval_minutes: int,
    noise_configs: list
) -> pd.Series:
    """
    向数据序列添加由多个正弦波叠加组成的噪声。
    """
    # 创建时间轴 t (单位: 分钟)
    t = np.arange(len(series)) * interval_minutes
    
    total_noise = np.zeros(len(series))
    
    for amp, period_min, phase in noise_configs:
        if period_min <= 0: continue
        # 正弦波公式
        wave = amp * np.sin(2 * np.pi * t / period_min + phase)
        total_noise += wave
        
    return series + total_noise

def main():
    # ==========================
    # 1. 路径与配置
    # ==========================
    script_dir = os.path.dirname(os.path.abspath(__file__))
    input_csv = os.path.join(script_dir, 'final_renewable_series.csv')
    output_csv = os.path.join(script_dir, 'final_renewable_series_5min.csv')

    # 噪声配置：(幅值kW, 周期Minutes, 相位弧度)
    NOISE_SETTINGS = [
        (2000, 120, 0),    # 低频大波动
        (500,  30,  1.5),  # 中频波动
        (100,  10,  0.5)   # 高频抖动
    ]

    # ==========================
    # 2. 读取数据
    # ==========================
    print(f"读取数据: {input_csv}")
    if not os.path.exists(input_csv):
        print("错误: 找不到输入文件，请先运行 run_calc.py")
        return

    df = pd.read_csv(input_csv)
    df[Cols.date_time] = pd.to_datetime(df[Cols.date_time])

    # ==========================
    # 3. 关键修复：去重
    # ==========================
    # 检查是否有重复时间戳
    duplicate_count = df.duplicated(subset=[Cols.date_time]).sum()
    if duplicate_count > 0:
        print(f"警告: 发现 {duplicate_count} 个重复时间点，正在去重...")
        # 保留第一次出现的记录，删除后续重复的
        df = df.drop_duplicates(subset=[Cols.date_time], keep='first')
    
    # 设置时间索引并排序
    df = df.set_index(Cols.date_time).sort_index()

    # ==========================
    # 4. 插值 (1H -> 5min)
    # ==========================
    print("正在进行插值 (1H -> 5min)...")
    
    # 使用 '5min' 替代 '5T' 以消除警告
    # 先 resample 生成空架子，再 interpolate 填充数值
    df_5min = df.resample('5min').interpolate(method='linear')

    # ==========================
    # 5. 添加正弦噪声
    # ==========================
    print("正在添加正弦波噪声...")
    
    original_power = df_5min[Cols.renewable]
    
    noisy_power = add_sine_wave_noise(
        original_power, 
        interval_minutes=5, 
        noise_configs=NOISE_SETTINGS
    )
    
    # 物理约束：功率不小于 0
    noisy_power = noisy_power.clip(lower=0)
    
    df_5min[Cols.renewable] = noisy_power

    # ==========================
    # 6. 保存结果
    # ==========================
    df_5min = df_5min.reset_index()
    
    print(f"保存结果至: {output_csv}")
    print("前5行预览:")
    print(df_5min.head())
    
    df_5min.to_csv(output_csv, index=False)
    print("完成！")

if __name__ == "__main__":
    main()