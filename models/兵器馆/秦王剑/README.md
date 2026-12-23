# 秦王剑

《史记》写到“王负剑”，殿上的一瞬便有了长剑的分量。复原版让大片暖金色的剑身留白，把繁密的纹样收在剑格与剑衣上。青绿的夔目、朱色的飞羽和绛绦是对秦廷气氛的艺术推想。

以[《史记·刺客列传》](https://zh.wikisource.org/zh/史記/卷086)为叙事线索，长剑轮廓参考[秦始皇帝陵博物院一号坑陈列](https://www.bmy.com.cn/pitone.html)中的秦青铜剑。俑坑出土器只作风格参照，秦王佩剑的具体装饰无从据此确定。

## 生成

在仓库根目录运行，使用已安装的 Blender。造型、纹饰与材质均由代码生成。

```bash
python models/兵器馆/秦王剑/build.py
python shared/blender/launcher.py models/兵器馆/秦王剑/build.py -- --preview
python shared/blender/launcher.py models/兵器馆/秦王剑/build.py -- --preview --detail
```

第一条只生成复原版工程，后两条分别渲染全景和局部。在 `shared/blender/launcher.py` 命令中去掉 `--preview` 可渲染大图。输出位于 `output/models/兵器馆/秦王剑/`。
