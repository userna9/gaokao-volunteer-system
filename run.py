"""项目入口。用法：

    python run.py --demo                      # 运行指导书三个测试场景并导出报告
    python run.py --rank 18000 --subjects 物理+化学+生物   # 交互式生成志愿方案
"""
from src.legacy.cli import main


if __name__ == "__main__":
    raise SystemExit(main())
