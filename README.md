# 狐蒂云活动监控爬虫

监控狐蒂云促销活动页面，检测新上架产品和购买状态变化，通过 Server酱 推送到微信。

## 文件说明

- `monitor.py` - 主程序
- `monitor_data.json` - 保存的产品数据（自动生成）

## 配置

编辑 `monitor.py` 顶部的配置区域：

```python
SERVERCHAN_SENDKEY = "你的SendKey"  # Server酱推送key
CHECK_INTERVAL_MIN = 30  # 最小检查间隔(秒)
CHECK_INTERVAL_MAX = 60  # 最大检查间隔(秒)
```

## 使用方法

**前台运行**：
```bash
python3 monitor.py
```

**后台运行**：
```bash
nohup python3 -u monitor.py > monitor.log 2>&1 &
```

**查看日志**：
```bash
tail -f monitor.log
```

**停止监控**：
```bash
pkill -f monitor.py
```

## 通知内容

- 🆕 新上架产品
- ✅ 产品变为可购买
- ❌ 产品售罄
- 💲 价格变化

## 依赖

仅需 Python 3 + requests（系统自带）