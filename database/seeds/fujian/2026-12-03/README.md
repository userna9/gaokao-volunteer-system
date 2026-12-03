# 福建分专业录取与转专业资料补录 · 2026 年 12 月 3 日

本批补录八所高校面向福建考生的普通高考分专业录取记录。2024 年 80 条、2025 年 199 条、2026 年 64 条。学校官网和招生官网字段不参与本次导入。

professional.json 中每条记录按年份、首选科目、院校名、批次、选科原文、专业、录取人数、最高分、最低分、最低位次、来源 URL 排列。选科、实际录取人数和位次按原表收录，缺值留空。华北水利水电大学、天津工业大学原表所列最低位次已对照同年福建官方一分一段表。福建技术师范学院及华东师范大学原表未提供专业录取人数。池州学院来源是学校当日录取快报。

sources.json 保存校方原文链接和下载页面的 SHA-256。school-policies.json 保存四所院校的教务通知或校级管理文件，其中福建理工大学的校级文件可通过城市与环境学院公开通知的附件打开。

在项目根目录运行下列命令预检查。需要入库时分别加 --apply。专业录取导入重复执行会跳过完全相同的行，遇到同一记录的内容冲突会退出。院校内容导入保留已有字段和管理员编辑。

    python tools/import_fujian_professional.py database/seeds/fujian/2026-12-03/professional.json
    python tools/import_school_portal.py database/seeds/fujian/2026-12-03/school-policies.json --fill-missing
