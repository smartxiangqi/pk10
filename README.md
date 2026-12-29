# PK10 综合模拟平台

本项目为无真实资金的 PK10 模拟数据演示网站。仅展示虚构模拟数据，不连接真实彩票销售、投注、支付、充值或提现。

## 部署
本仓库可连接 Render 部署。服务启动命令：`uvicorn app.main:app --host 0.0.0.0 --port $PORT`。

## 默认演示管理员
用户名 `admin`。首次部署前请在 Render 环境变量中设置 `PK10_ADMIN_PASSWORD`（强密码）及 `PK10_SECRET`（随机长密钥）。

注意：Render 免费实例的本地文件系统不持久，SQLite 数据可能在重启或重新部署后丢失；本配置仅用于体验测试。正式使用请配置持久磁盘或托管数据库。


## 一键部署到 Render

[![Deploy to Render](https://render.com/images/deploy-to-render-button.svg)](https://dashboard.render.com/blueprint/new?repo=https://github.com/smartxiangqi/pk10)

点击后在 Render 中连接 GitHub 仓库，设置 `PK10_ADMIN_PASSWORD` 强密码并确认部署。
