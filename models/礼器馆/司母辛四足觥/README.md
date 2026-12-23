# 司母辛四足觥

WorldForge / 礼器馆。以1976年河南安阳殷墟妇好墓出土、河南博物院收藏的商代青铜盛酒器为参考，制作兽首卷角、四足、尾部鋬手以及卷龙、夔龙、羽翅与云雷纹相结合的三维数字藏品。

器物通高约36厘米、通长46.5厘米，参照馆藏总体尺寸。其余细部尺寸、纹饰、颜色与表面保存状态为艺术化近似，并非文物测绘或精确复原。两版分别表现灰绿与铜褐锈蚀、推想未老化青铜的温润金属反射；使用相同摄影照明和背景；材质预览使用随视角调整的标准棚拍环境光，方便从各个方向观看。器身内腔与器盖独立建模，三维浮雕与材质均由代码生成，不使用照片贴图或外部网格。纹饰仅独立设计近似古代纹样，不复制现代参考图片或线描图。没有可验证的铭文细部不作精确复刻。

在 Blender 的大纲视图中选中「兽首器盖 · 独立几何」，按 `G`、`Z` 可沿竖直方向提盖。卷角、耳、兽目和盖上的浮雕随盖移动，器身与足部纹饰留在原位。

## 生成

安装 Blender 后，在 VS Code 中直接运行本目录的 `build.py`（或 `python build.py`），自动寻找 Blender 并生成现存版、复原版两份工程。也可以运行 `shared/blender/launcher.py` 选择作品。

从 Blender 命令行运行：

```bash
blender -b -P build.py -- --preview
blender -b -P build.py -- --preview --restored
```

使用 `--build-only` 仅生成工程，去掉 `--preview` 可渲染更高分辨率。输出位于仓库根目录 `output/models/礼器馆/司母辛四足觥/`，中文命名，不提交生成文件。

## 参考

- [河南博物院：司母辛四足觥](https://www.chnmus.net/sitesources/hnsbwy/page_pc/dzjp/zpjc/qtq/article740e3c24b40e405d8411ce60bb1f1940.html)，器物身份、整体尺寸与外观资料。
- [河南博物院：司母辛四足觥深度品鉴](https://www.chnmus.net/sitesources/hnsbwy/page_pc/dzjp/mzyp/smxszg/list1.html)，器形和纹饰描述。
- [中国国家博物馆：“后母辛”青铜觥](https://www.chnmuseum.cn/zp/zpml/kgfjp/202107/t20210728_250875.shtml)，同类器物的组合、器形与装饰参照。

馆藏图文仅用来了解器物，不将第三方图片、线描或原始资产写入工程。原创代码按仓库根目录许可分发。
