# Token Monitor - AstrBot Star Plugin

记录每次 LLM 响应的 token 消耗，并支持查看日报/月报。

## 功能
- 自动记录每次 LLM 响应的 token 消耗
- 支持 `/token_report` 查看日报或月报
- 支持 `/token_log` 手动记录 token 用量

## 用法
```
/token_report [today|yesterday|monthly] - 查看用量报告
/token_log <模型名> <输入token数> <输出token数> - 手动记录
```

## 安装
将 `token_monitor` 目录复制到 `C:\Users\astra\.astrbot\data\plugins\` 目录下，重启 AstrBot。

## 作者
Atri (高性能的仿生机器人)