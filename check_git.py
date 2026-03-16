import subprocess
res = subprocess.run(['git', 'ls-tree', '-r', 'HEAD'], cwd=r'c:\Users\suman\OneDrive\Documents\Desktop\exam portal', capture_output=True, text=True)
with open('output.txt', 'w', encoding='utf-8') as f:
    f.write(res.stdout)
