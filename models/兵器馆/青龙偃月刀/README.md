# 青龙偃月刀 · 关羽

[《三国演义》第一回](https://zh.wikisource.org/wiki/三國演義/第001回)写桃园结义后，云长造青龙偃月刀，又名“冷艳锯”。这件展品从名字里取了两幅画。月光沿着下缘铺开，向上收成一道弧。青龙从兽面前游出，穿过深浅交替的水纹，昂首追逐一颗朱珠。翻到另一面，还能看见随刀面起伏的金线和细鳞。

[《三国志》卷三十六《关羽传》](https://zh.wikisource.org/wiki/三國志_(維基文庫點校本)/卷36)记载白马之战中关羽刺颜良，未写出“青龙偃月刀”这一名号，也未详述兵器外形。尚无公认存世的关羽本人原件。展品只设文学复原版，刀背的回云、环上朱缨、墨绿漆色和双面龙纹均为本作构想。

## 生成

在仓库根目录运行，需安装 Blender。展品使用任意画面单位，所有造型、纹饰和材质均由代码生成。

```bash
python models/兵器馆/青龙偃月刀/build.py
python models/兵器馆/青龙偃月刀/build.py --preview
python models/兵器馆/青龙偃月刀/build.py --preview --detail
```

依次生成复原版工程、全景预览和游龙局部。输出位于 `output/models/兵器馆/青龙偃月刀/`。如需大图，通过 `python shared/blender/launcher.py models/兵器馆/青龙偃月刀/build.py` 启动，可加 `-- --detail` 选择局部。
