import matplotlib.pyplot as plt
import numpy as np

# Data from Table V
instances = ['Small_01', 'Medium_01', 'Large_01', 'ITC2007_comp01']

# Means
cp_only_means = [180, 620, 2070, 920]
cp_ga_means = [90, 462, 1790, 886]
cp_ts_means = [0, 80, 920, 890]
full_hybrid_means = [8, 74, 976, 872]

# Standard Deviations (Errors)
cp_only_std = [0, 0, 0, 0]
cp_ga_std = [7.07, 19.24, 14.14, 19.49]
cp_ts_std = [0, 0, 0, 0]
full_hybrid_std = [4.47, 19.49, 33.62, 13.04]

x = np.arange(len(instances))
width = 0.2

fig, ax = plt.subplots(figsize=(12, 7))

# Plotting bars with error bars
rects1 = ax.bar(x - 1.5*width, cp_only_means, width, yerr=cp_only_std, label='CP-Only ($S_0$)', capsize=5, color='#4477AA')
rects2 = ax.bar(x - 0.5*width, cp_ga_means, width, yerr=cp_ga_std, label='CP + GA (No TS)', capsize=5, color='#66CCEE')
rects3 = ax.bar(x + 0.5*width, cp_ts_means, width, yerr=cp_ts_std, label='CP + TS (No GA)', capsize=5, color='#228833')
rects4 = ax.bar(x + 1.5*width, full_hybrid_means, width, yerr=full_hybrid_std, label='CP + GA + TS (Full)', capsize=5, color='#CC6677')

# Formatting
ax.set_ylabel('Soft Constraint Penalty Score', fontsize=12, fontweight='bold')
ax.set_title('Algorithmic Performance Across Representative Instances (Table V)', fontsize=14, fontweight='bold')
ax.set_xticks(x)
ax.set_xticklabels(instances, fontsize=11)
ax.legend(fontsize=10)
ax.grid(axis='y', linestyle='--', alpha=0.7)

plt.tight_layout()
plt.show()