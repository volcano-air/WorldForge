# 亚丑钺 · Ya Chou Yue

WorldForge / 兵器馆。参考山东博物馆所藏商代亚丑钺，重现其最具辨识度的人面透雕、圆目、卷曲鼻纹、露齿口部、边缘装饰和亚丑徽记。

本项目为艺术化的数字陈列模型，未使用实测尺寸或制造结构。以器物本体为展示主体，不推测没有充分依据的原有柄部。

## 展示版本

- **现存版**：参考馆藏外观，表现青铜表面的色差、绿色锈蚀和岁月痕迹。
- **复原版**：推想较完整、未老化的青铜表面，以偏暖的铜褐色、金属反射与细微的程序化表面纹理表现纹饰。并非原始色彩或工艺的考古结论。

根据山东地方志档案，藏品的正反面纹饰与铭文相同。两版使用相同的常规固定棚拍照明、背景及构图；正反面徽记方向按资料近似表现，转动观察仍保留表面材质的自然反射。模型轮廓、镂空、浮雕、徽记与材质均由代码生成，不使用图片贴图。

## 生成

在 VS Code 直接运行本目录的 `build.py`（或 `python build.py`），会自动启动 Blender 并生成两版 `.blend` 工程。无需另外安装 `bpy`。以下命令为可选的 Blender 原生调用方式。

在本目录运行：

```bash
blender -b -P build.py -- --preview
blender -b -P build.py -- --preview --restored
```

将 `--preview` 换为 `--build-only` 可只生成工程文件，或移除 `--preview` 渲染更高分辨率。文件生成在仓库根目录的 `output/models/兵器馆/亚丑钺/`（`亚丑钺-现存版`、`亚丑钺-复原版`），不提交生成文件或渲染结果。

## 参考

- [香港古物古蹟办事处：亚丑钺](https://www.amo.gov.hk/sc/about-us/online-articles/20240523/index.html)，山东博物馆藏品介绍和图像。徽记为依据公布图像手绘的视觉近似，不作为新的铭文释读。
- [Gary Todd: Shang Bronze Yue Axe](https://commons.wikimedia.org/wiki/File:Shang_Bronze_Yue_Axe_(10127648613).jpg)，CC0 1.0，馆藏外观参考。
- [G41rn8: Jinan 2009 1154.jpg](https://commons.wikimedia.org/wiki/File:Jinan_2009_1154.jpg)，CC BY-SA 4.0，仅作对照观察。

- [山东地方志资料归档：青州苏埠屯墓地一号墓出土铜器](https://shandong-chorography.org/database/a/section/70/article/482/)，用于核对正反面装饰。

参考照片未作为贴图或资产写入生成的工程。
