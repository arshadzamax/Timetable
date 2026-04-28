import matplotlib.pyplot as plt
import numpy as np

# Data from Table VI
algorithms = ['CP-Only ($S_0$)', 'CP+GA (No TS)', 'CP+GA+TS (Full Hybrid)', 'CP+TS (No GA)']
ranks = [4.00, 2.94, 1.72, 1.28]

fig, ax = plt.subplots(figsize=(10, 5))

# Plotting horizontal bars
bars = ax.barh(algorithms, ranks, color=['#4477AA', '#66CCEE', '#CC6677', '#228833'])

# Formatting
ax.set_xlabel('Average Friedman Rank (Lower is Better)', fontsize=12, fontweight='bold')
ax.set_title('Average Friedman Ranks of Algorithmic Configurations', fontsize=14, fontweight='bold')
ax.set_xlim(0, 4.5)

# Add rank values to the end of the bars for clarity
for bar in bars:
    ax.text(bar.get_width() + 0.05, bar.get_y() + bar.get_height()/2, 
            f'{bar.get_width():.2f}', 
            va='center', ha='left', fontsize=11, fontweight='bold')

plt.tight_layout()
plt.show()