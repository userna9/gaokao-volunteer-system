# 研究页面改版前的保存点

保存点：`backups/ui/research-ui-before-editorial-20261116-212344.zip`

压缩包保存改版前的前端源代码、研究页面图片、设计说明和前端依赖清单，包含逐文件 SHA-256 清单。归档已通过完整性检查；未包含数据库、账号信息或环境配置。

本次视觉尝试集中在 `frontend/src/research-editorial.css`，由 `frontend/src/main.ts` 最后一行导入。如只需恢复本次视觉尝试之前的页面，删除这条导入即可，之前的按钮设计和页面逻辑会继续生效。若以后同时改动了相关组件，请先对比备份中的对应文件，按需恢复，避免覆盖后续修改。

备份 SHA-256：`073ed18dfafa0b85072cad389dd9a873e72f3a97c3ef54e48b2c3ff56efc4c21`
