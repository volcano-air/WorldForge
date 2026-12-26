# 方天画戟 · 吕布

“龙驹跳踏起天风，画戟荧煌射秋水。”[《三国演义》第五回](https://zh.wikisource.org/wiki/三國演義/第005回)写虎牢关前的吕布，一身红锦，披兽面甲，骑赤兔马。画戟两侧的月弧借了诗里的秋水，明亮的外缘围住一带深青，内侧以金线画卷云。红锦和兽面也从吕布身上移到戟上，化成朱绫和中央的金饰。

[第三回](https://zh.wikisource.org/wiki/三國演義/第003回)明写吕布“手执方天画戟”。[《三国志》卷七《吕布传》](https://zh.wikisource.org/wiki/三國志_(維基文庫點校本)/卷07)有营门射戟的故事，记载吕布射中戟的小支，未载这件画戟的详细形貌。尚无公认存世的吕布本人原件。展品只设文学复原版，双月的对称轮廓、月间留白、朱漆和纹样均为艺术选择。

## 生成

在仓库根目录运行，需安装 Blender。展品使用任意画面单位，所有造型、纹饰和材质均由代码生成。

```bash
python models/兵器馆/方天画戟/build.py
python models/兵器馆/方天画戟/build.py --preview
python models/兵器馆/方天画戟/build.py --preview --detail
```

依次生成复原版工程、全景预览和双月局部。输出位于 `output/models/兵器馆/方天画戟/`。如需大图，通过 `python shared/blender/launcher.py models/兵器馆/方天画戟/build.py` 启动，可加 `-- --detail` 选择局部。
