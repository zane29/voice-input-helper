# 🎙️ 语音输入助手

一个简洁的 Python 语音输入解决方案，使用 Paraformer-zh 模型（220MB，中文特化，纯 CPU 运行）。

## 功能特性

- ✅ **按住说话** - 按住快捷键开始录音，松开自动识别
- ✅ **中文优化** - 专为中文语音识别优化
- ✅ **纯 CPU 运行** - 无需 GPU，普通电脑即可使用
- ✅ **静音自动停止** - 停止说话 1.5 秒后自动结束录音
- ✅ **自动粘贴** - 识别后自动输入到光标位置

## 环境要求

- Python 3.8+
- 麦克风

## 安装

```bash
# 1. 克隆仓库
git clone https://github.com/your-username/voice-input-helper.git
cd voice-input-helper

# 2. 创建虚拟环境（推荐）
python -m venv venv

# 3. 激活环境
# Windows:
venv\Scripts\activate
# Mac/Linux:
source venv/bin/activate

# 4. 安装依赖
pip install -r requirements.txt
```

## 使用方法

```bash
python voice_input.py
```

### 操作说明

| 操作 | 说明 |
|------|------|
| 按住 `Ctrl+Alt+V` | 开始录音（听到"嘀"声） |
| 说话 | 正常语速，普通话最佳 |
| 松开快捷键 | 停止录音，自动识别并输入 |

### 配置修改

如需修改快捷键，编辑 `voice_input.py` 开头的配置：

```python
CONFIG = {
    "hotkey": "<ctrl>+<shift>+v",  # 改成你喜欢的组合
    # ... 其他配置
}
```

## 依赖说明

| 包 | 说明 |
|-----|------|
| funasr | 语音识别模型（Paraformer-zh） |
| sounddevice | 音频录制 |
| numpy | 音频数据处理 |
| pynput | 键盘监听 |
| pyperclip | 剪贴板操作 |
| pyautogui | 自动粘贴 |

## 模型信息

- **模型**: Paraformer-zh
- **大小**: 约 220MB
- **首次运行**: 自动下载
- **识别速度**: 10-20 倍实时（普通 CPU）

## 注意事项

1. 确保麦克风已正确配置
2. 首次运行需联网下载模型（约 220MB）
3. 使用时鼠标光标需在输入框位置

## License

MIT
