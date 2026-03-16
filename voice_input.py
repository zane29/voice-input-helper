#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
语音输入助手 - 按住快捷键说话，自动转文字并粘贴到光标位置
支持纯CPU运行，中文优化

使用方法:
    1. 安装依赖: pip install -r requirements.txt
    2. 运行: python voice_input.py
    3. 按住 Ctrl+Alt+V 说话，松开自动输入文字
"""

import os
import sys
import time
import threading
import tempfile
import wave
import json
import subprocess

# 音频录制
import sounddevice as sd
import numpy as np

# 键盘监听
from pynput import keyboard

# 剪贴板和自动粘贴
import pyperclip
import pyautogui

# 可选：系统托盘图标
try:
    from PIL import Image, ImageDraw
    import pystray
    TRAY_AVAILABLE = True
except ImportError:
    TRAY_AVAILABLE = False

# 语音模型
from funasr import AutoModel


# ============ 配置区域 ============
CONFIG = {
    "hotkey": "<ctrl>+<alt>+v",  # 触发快捷键（按住说话）
    "model_id": "paraformer-zh",  # 中文特化模型，220MB
    "sample_rate": 16000,        # 采样率
    "channels": 1,               # 单声道
    "dtype": np.int16,           # 16位音频
    "silence_threshold": 500,    # 静音检测阈值
    "max_silence_duration": 1.5, # 最大静音时长（秒）后自动停止
    "min_record_duration": 0.5,  # 最短录音时长（秒）
    "auto_paste": True,          # 自动粘贴
    "add_space": True,           # 文字前加空格（可选）
    "play_beep": True,           # 播放提示音
}


# 全局状态
is_recording = False
audio_buffer = []
recording_thread = None
silence_start_time = None
model = None


# ============ 音频处理 ============
def play_beep(frequency=800, duration=0.1):
    """播放提示音"""
    if not CONFIG["play_beep"]:
        return
    try:
        t = np.linspace(0, duration, int(CONFIG["sample_rate"] * duration), False)
        beep = np.sin(2 * np.pi * frequency * t) * 0.3
        sd.play(beep.astype(np.float32), CONFIG["sample_rate"])
        sd.wait()
    except:
        pass


def get_audio_level(indata):
    """计算音频音量级别"""
    return np.abs(indata).mean()


def record_audio():
    """录音线程函数"""
    global audio_buffer, is_recording, silence_start_time
    audio_buffer = []
    silence_start_time = None

    def callback(indata, frames, time_info, status):
        global silence_start_time
        
        if not is_recording:
            raise sd.CallbackStop()
            
        audio_buffer.append(indata.copy())
        
        # 静音检测
        level = get_audio_level(indata)
        if level < CONFIG["silence_threshold"]:
            if silence_start_time is None:
                silence_start_time = time.time()
            else:
                silence_duration = time.time() - silence_start_time
                if silence_duration > CONFIG["max_silence_duration"] and len(audio_buffer) > CONFIG["min_record_duration"] * CONFIG["sample_rate"] / 1024:
                    # 静音超时，自动停止
                    is_recording = False
                    raise sd.CallbackStop()
        else:
            silence_start_time = None

    try:
        with sd.InputStream(
            samplerate=CONFIG["sample_rate"],
            channels=CONFIG["channels"],
            dtype=CONFIG["dtype"],
            blocksize=1024,
            callback=callback
        ):
            while is_recording:
                time.sleep(0.1)
    except sd.CallbackStop:
        pass
    except Exception as e:
        print(f"录音错误: {e}")
        is_recording = False


def save_audio_to_wav(audio_data, filename):
    """保存音频为WAV文件"""
    if not audio_data:
        return False
    # 合并音频块
    audio_array = np.concatenate(audio_data, axis=0)

    # 确保是int16格式
    if audio_array.dtype != np.int16:
        audio_array = (audio_array * 32767).astype(np.int16)

    with wave.open(filename, 'wb') as wf:
        wf.setnchannels(CONFIG["channels"])
        wf.setsampwidth(2)  # 16bit = 2 bytes
        wf.setframerate(CONFIG["sample_rate"])
        wf.writeframes(audio_array.tobytes())

    return True


# ============ 语音识别 ============
def load_model():
    """加载语音识别模型"""
    global model
    if model is None:
        print("正在加载中文语音模型（首次使用需下载约220MB）...")
        try:
            model = AutoModel(
                model=CONFIG["model_id"],
                model_revision="v2.0.4",
                device="cpu",  # 强制CPU运行
                disable_pbar=True,
                disable_log=True
            )
            print("✓ 模型加载完成！")
        except Exception as e:
            print(f"模型加载失败: {e}")
            sys.exit(1)
    return model


def transcribe_audio(wav_file):
    """语音识别"""
    try:
        model = load_model()
        result = model.generate(input=wav_file)
        if result and len(result) > 0:
            text = result[0].get("text", "")
            # 清理标点
            text = text.strip()
            return text
        return ""
    except Exception as e:
        print(f"识别错误: {e}")
        return ""


# ============ 自动粘贴 ============
def auto_paste_text(text):
    """自动粘贴文字到当前输入框"""
    if not text:
        return
    # 复制到剪贴板
    pyperclip.copy(text)
    time.sleep(0.1)  # 短暂延迟确保剪贴板更新

    # 模拟粘贴快捷键 (Ctrl+V)
    pyautogui.keyDown('ctrl')
    pyautogui.keyDown('v')
    pyautogui.keyUp('v')
    pyautogui.keyUp('ctrl')

    print(f"已输入: {text}")


# ============ 主流程 ============
def on_hotkey_press():
    """快捷键按下 - 开始录音"""
    global is_recording, recording_thread
    if is_recording:
        return

    print("\n🎤 开始录音...（松开快捷键或静音自动停止）")
    play_beep(800, 0.1)  # 开始提示音

    is_recording = True
    recording_thread = threading.Thread(target=record_audio)
    recording_thread.start()


def on_hotkey_release():
    """快捷键释放 - 停止录音并识别"""
    global is_recording
    if not is_recording:
        return

    is_recording = False
    print("⏹ 停止录音，正在识别...")
    play_beep(600, 0.1)  # 停止提示音

    # 等待录音线程结束
    if recording_thread:
        recording_thread.join(timeout=2)

    # 保存临时音频文件
    with tempfile.NamedTemporaryFile(suffix=".wav", delete=False) as tmp:
        tmp_path = tmp.name

    try:
        if save_audio_to_wav(audio_buffer, tmp_path):
            # 语音识别
            text = transcribe_audio(tmp_path)
            
            if text:
                print(f"识别结果: {text}")
                
                # 自动粘贴
                if CONFIG["auto_paste"]:
                    # 延迟一点确保焦点正确
                    time.sleep(0.2)
                    auto_paste_text(text)
            else:
                print("未能识别到语音")
        else:
            print("录音时间太短")
            
    finally:
        # 清理临时文件
        try:
            os.unlink(tmp_path)
        except:
            pass


# ============ 键盘监听 ============
class VoiceInputListener:
    def __init__(self):
        self.pressed = False
        self.listener = None
        # 解析快捷键
        self.hotkey_parts = self.parse_hotkey(CONFIG["hotkey"])

    def parse_hotkey(self, hotkey_str):
        """解析快捷键字符串"""
        parts = hotkey_str.lower().replace("<", "").replace(">", "").split("+")
        return set(parts)

    def match_hotkey(self, current_keys):
        """检查当前按键是否匹配快捷键"""
        current = set()
        for key in current_keys:
            key_str = str(key).replace("Key.", "").lower()
            current.add(key_str)
        
        # 检查是否包含所有必需的键
        return self.hotkey_parts.issubset(current)

    def on_press(self, key):
        """按键按下"""
        if self.pressed:
            return
            
        try:
            # 获取当前所有按下的键
            key_str = str(key).lower().replace("key.", "")
            
            # 检查是否是Ctrl+Alt+V组合
            if key == keyboard.KeyCode.from_char('v'):
                # 检查修饰键状态
                ctrl_pressed = any(
                    k in [keyboard.Key.ctrl, keyboard.Key.ctrl_l, keyboard.Key.ctrl_r] 
                    for k in self.get_pressed_keys()
                )
                alt_pressed = any(
                    k in [keyboard.Key.alt, keyboard.Key.alt_l, keyboard.Key.alt_r] 
                    for k in self.get_pressed_keys()
                )
                
                if ctrl_pressed and alt_pressed:
                    self.pressed = True
                    on_hotkey_press()
        except:
            pass

    def on_release(self, key):
        """按键释放"""
        if not self.pressed:
            return
        
        try:
            # 检查是否是快捷键中的键被释放
            key_str = str(key).lower().replace("key.", "")
            if key_str in self.hotkey_parts or key in [
                keyboard.Key.ctrl, keyboard.Key.ctrl_l, keyboard.Key.ctrl_r,
                keyboard.Key.alt, keyboard.Key.alt_l, keyboard.Key.alt_r
            ]:
                self.pressed = False
                on_hotkey_release()
        except:
            pass

    def get_pressed_keys(self):
        """获取当前按下的键"""
        return []

    def start(self):
        """启动监听"""
        print(f"语音输入助手已启动！")
        print(f"按住 {CONFIG['hotkey']} 说话，松开自动输入文字")
        print("按 Ctrl+C 退出\n")
        
        # 预加载模型
        threading.Thread(target=load_model, daemon=True).start()
        
        # 使用更简单的方式：直接监听组合键
        with keyboard.GlobalHotKeys({
            CONFIG["hotkey"]: self.trigger_press,
            f"<ctrl>+<alt>+<shift>+v": self.trigger_release  # 备用释放键
        }) as h:
            h.join()

    def trigger_press(self):
        """触发开始"""
        if not self.pressed:
            self.pressed = True
            threading.Thread(target=on_hotkey_press).start()

    def trigger_release(self):
        """触发结束（备用）"""
        if self.pressed:
            self.pressed = False
            on_hotkey_release()


def reliable_listener():
    """可靠的实现方式"""
    print("=" * 50)
    print("🎙️ 语音输入助手")
    print("=" * 50)
    print(f"快捷键: {CONFIG['hotkey']}")
    print("操作: 按住快捷键 → 说话 → 松开 → 自动输入文字")
    print("-" * 50)
    
    # 后台加载模型
    def init():
        print("⏳ 正在加载模型...")
        load_model()
        print("✅ 就绪！\n")
    
    threading.Thread(target=init, daemon=True).start()

    recording = False
    ctrl_pressed = False
    alt_pressed = False

    def on_press(key):
        nonlocal ctrl_pressed, alt_pressed, recording
        
        if key in [keyboard.Key.ctrl, keyboard.Key.ctrl_l, keyboard.Key.ctrl_r]:
            ctrl_pressed = True
        elif key in [keyboard.Key.alt, keyboard.Key.alt_l, keyboard.Key.alt_r]:
            alt_pressed = True
        elif hasattr(key, 'char') and key.char == 'v' and ctrl_pressed and alt_pressed:
            if not recording:
                recording = True
                on_hotkey_press()
            return False  # 阻止默认行为

    def on_release(key):
        nonlocal ctrl_pressed, alt_pressed, recording
        
        if key in [keyboard.Key.ctrl, keyboard.Key.ctrl_l, keyboard.Key.ctrl_r]:
            if recording:
                recording = False
                ctrl_pressed = False
                on_hotkey_release()
            else:
                ctrl_pressed = False
        elif key in [keyboard.Key.alt, keyboard.Key.alt_l, keyboard.Key.alt_r]:
            if recording:
                recording = False
                alt_pressed = False
                on_hotkey_release()
            else:
                alt_pressed = False

    with keyboard.Listener(on_press=on_press, on_release=on_release) as listener:
        listener.join()


# ============ 主入口 ============
if __name__ == "__main__":
    try:
        reliable_listener()
    except KeyboardInterrupt:
        print("\n\n已退出")
    except Exception as e:
        print(f"\n错误: {e}")
        import traceback
        traceback.print_exc()
