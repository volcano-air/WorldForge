# 司母戊鼎

WorldForge / 礼器馆。参考中国国家博物馆藏商代司母戊青铜方鼎（国博现用名称为后母戊鼎），将长方形鼎腹、四柱足、双立耳、周缘饕餮纹与细密云雷纹制作成可自由观察的三维数字展品。

总体尺寸以国博公布的高约 133 cm、长约 110 cm、宽约 78 cm 为参考，采用米制单位。其余细部尺寸、表面状态、纹样和鼎内铭文位置均为艺术化近似，不作为文物精密三维测绘或铭文释读成果。

## 展示版本

- **现存版**：灰绿与铜褐交错的锈蚀、柔和的铸造边缘和细微表面起伏。
- **复原版**：推想较完整、未长期老化的铜合金外观，强调温润金属反射与浮雕层次，并非原始合金色泽的考古结论。

鼎身采用连续内外壁，立耳为真实镂空。四面周缘纹饰、柱足、耳部装饰与内壁铭文均为独立生成的三维几何，材质来自程序节点。没有照片贴图、外部网格或展台。两版共享同一套固定棚拍照明和中性背景，默认标准材质预览，支持自由旋转查看。

## 生成

安装 Blender。在 VS Code 直接运行本目录的 `build.py`，或在终端运行 `python build.py`，自动寻找 Blender 并生成两个工程文件。也可从仓库根目录运行 `shared/blender/launcher.py` 选择所需版本。

如直接使用 Blender：

```bash
blender -b -P build.py -- --preview
blender -b -P build.py -- --preview --restored
```

改为 `--build-only` 仅生成工程，去掉 `--preview` 可进行更高分辨率的渲染。输出位于仓库根目录 `output/models/礼器馆/司母戊鼎/`，中文文件名分别为司母戊鼎-现存版和司母戊鼎-复原版，生成文件不入 Git。

## 参考与来源

- [中国国家博物馆：“后母戊”青铜方鼎](https://www.chnmuseum.cn/zp/zpml/kgfjp/202008/t20200824_247255.shtml)，器物名称、装饰分类及历史信息。
- [百年国博：后母戊鼎](https://www.chnmuseum.cn/portals/0/web/zt/100n/guobao_content-4.html)，整体尺寸资料。
- Gary Todd：[全形照片](https://commons.wikimedia.org/wiki/File:Bronze_%22Hou_Mu_Wu%22_Ding,_Late_Shang_Dynasty.jpg)、[局部纹饰照片](https://commons.wikimedia.org/wiki/File:Bronze_%22Hou_Mu_Wu%22_ding_closeup.jpg)、[柱足照片](https://commons.wikimedia.org/wiki/File:Bronze_%22Hou_Mu_Wu%22_ding_leg.jpg)、[端面及立耳照片](https://commons.wikimedia.org/wiki/File:Late_Shang_bronze_%22Hou_Mu_Wu%22_ding_(9835218215).jpg)，均标记为 CC0 1.0，作为外观参考。
- [上海博物馆藏《司母戊方鼎拓本》](https://commons.wikimedia.org/wiki/File:%E5%8F%B8%E6%AF%8D%E6%88%8A%E6%96%B9%E9%BC%8E%E6%8B%93%E6%9C%AC.jpg)，1949 年，Wikimedia Commons 标记为公有领域，古代装饰布局与铭文的独立手绘参考。

参考图片仅用于观察器物及历史纹饰；未将其复制到工程或仓库中。生成代码的许可遵循仓库根目录说明。
