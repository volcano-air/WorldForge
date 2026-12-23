# 汉·尚方斩马剑

朱云在朝堂上请赐尚方斩马剑，直谏后攀折殿槛。复原版取这一瞬间的肃静，以清冷的剑身与朱地云气相映，把最细的游螭留给剑璏。

故事见[《汉书》卷六十七·朱云传](https://zh.wikisource.org/zh/漢書/卷067)。玉具剑的装饰参考故宫博物院藏[白玉兽面纹剑璏](https://www.dpm.org.cn/collection/jade/233817.html)和[白玉剑首](https://www.dpm.org.cn/collection/jade/233815.html)。史书留下了剑名，画面中的玉饰、绶色与云纹是结合汉代器物风格的艺术复原。

## 生成

在仓库根目录运行，使用已安装的 Blender。造型、纹饰与材质均由代码生成。

```bash
python models/兵器馆/汉·尚方斩马剑/build.py
python shared/blender/launcher.py models/兵器馆/汉·尚方斩马剑/build.py -- --preview
python shared/blender/launcher.py models/兵器馆/汉·尚方斩马剑/build.py -- --preview --detail
```

第一条只生成复原版工程，后两条分别渲染全景和局部。在 `shared/blender/launcher.py` 命令中去掉 `--preview` 可渲染大图。输出位于 `output/models/兵器馆/汉·尚方斩马剑/`。
