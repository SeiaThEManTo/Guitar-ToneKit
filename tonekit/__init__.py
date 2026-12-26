"""ToneKit —— 面向音乐人的本地 AI 扒歌与吉他音色搭配工具。

模块划分：
    separation   AI 吉他分轨（Demucs）
    features     吉他轨音色特征提取
    guitar_db    品牌 / 型号 / 拾音器数据库
    recommend    风格匹配与效果链参数推荐
    chain_order  效果器信号流顺序引导
    chain        pedalboard 效果链渲染
    cli          命令行入口
"""

__version__ = "0.0.1b1"
