# 越王勾践剑 · Sword of Goujian

WorldForge / 兵器馆 的首件数字藏品。以馆藏文物外观为参考，使用 Blender 重建青铜、深色菱纹、鸟虫篆装饰与蓝绿镶嵌的视觉效果，并配置简洁的纯色背景与柔和灯光。

这是艺术化数字展示模型，并非测绘模型、实物尺寸复原或实体制造文件。细部形态、背面镶嵌布局和材质表现为参考照片基础上的视觉近似。

## 两种展示版本

- **Present-day（现存版）**：保留参考馆藏外观的暗化青铜、表面老化与部分镶嵌缺失。
- **Restored（想象复原版）**：沿用同一外观模型与纹饰，采用更完整的蓝绿镶嵌、明亮而未老化的青铜视觉材质、清晰铭文，并尝试加入低调的深红棕色丝质握部外观及自然的金属反射。这是艺术推想，并非文献证明的原始色彩或工艺。

两版共用棚拍柔光、环境与中性背景，分别输出独立 Blender 文件，渲染时另存 PNG。材质预览的环境光随视角旋转。两版均在铭文附近减弱菱纹对比，保留各自的矢量笔画。护手镶座、云纹与复原版的丝线缠绕均为艺术化表现。

## 生成

在 VS Code 直接运行本目录的 `build.py`（或 `python build.py`），会自动启动 Blender 并生成两版 `.blend` 工程。无需另外安装 `bpy`。以下命令为可选的 Blender 原生调用方式。

安装 Blender 4.x 或更新版本，也可以在本目录直接调用 Blender：

```bash
blender -b -P build.py -- --preview           # 现存版
blender -b -P build.py -- --preview --restored # 想象复原版
```

也可只生成场景，之后在 Blender 内调整灯光、视角和渲染设置：

```bash
blender -b -P build.py -- --build-only
blender -b -P build.py -- --build-only --restored
```

输出位于仓库根目录的 `output/models/兵器馆/越王勾践剑/`（现存版 `越王勾践剑-现存版`，复原版 `越王勾践剑-复原版`），所有几何、程序材质、灯光和矢量铭文均由 Python 生成，不使用任何位图贴图、外部模型或图像资产。移除 `--preview` 可使用更高的渲染设置。生成的 .blend 可直接打开并自由旋转观察，默认使用标准材质预览；F12 渲染，渲染窗口可另存图片。若日后用于网页 GLB 展示，程序材质需要单独适配 glTF 的材质格式；不影响当前源工程。

## 参考与素材

- [湖北省博物馆：越王勾践剑](https://www.hbww.org.cn/zgzb/p/4694.html)，文物身份及外观参考。
- [Siyuwj：Sword of Goujian, Hubei Provincial Museum, 2015-04-06 01-edit.jpg](https://commons.wikimedia.org/wiki/File:Sword_of_Goujian,_Hubei_Provincial_Museum,_2015-04-06_01-edit.jpg)，CC BY-SA 4.0，仅作观察参考，未复制照片作为整体贴图。
- `build.py` 内的现存版装饰轮廓根据 [Yutwong：Deciphering the sword.jpg](https://commons.wikimedia.org/wiki/File:Deciphering_the_sword.jpg) 的铭文笔画提取轮廓、矢量化并简化，形成代码内的二维轮廓数据，沿用 [CC BY-SA 3.0](https://creativecommons.org/licenses/by-sa/3.0/)；同一参考照片在复原版装饰轮廓中保留了更低对比度的可辨识笔画，并对局部断续处进行艺术化补全。使用该矢量铭文的改编作品在对外分享时保留署名及适用的相同方式共享要求。
