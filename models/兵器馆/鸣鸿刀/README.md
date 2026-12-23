# 鸣鸿刀

《洞冥记》所写的鸣鸿刀，会在手中化作一只赤鹊，飞入云中。复原版把时间停在变化的一瞬。刀格已经展翅，绛红和乌青的飞羽从金色羽轴上分开，几片落羽还在刀身旁。

故事取自[《洞冥记》卷三](https://ctext.org/dongmingji)。展翼的节奏与羽上的细线参考故宫博物院藏[朱雀铺首纹门扉画像石](https://www.dpm.org.cn/collection/sculpture/233889.html)。这里借用画像石的表现手法，主角仍是传说中的赤鹊。整体造型为艺术想象。

## 生成

在仓库根目录运行，使用已安装的 Blender。造型、纹饰与材质均由代码生成。

```bash
python models/兵器馆/鸣鸿刀/build.py
python shared/blender/launcher.py models/兵器馆/鸣鸿刀/build.py -- --preview
python shared/blender/launcher.py models/兵器馆/鸣鸿刀/build.py -- --preview --detail
```

第一条只生成复原版工程，后两条分别渲染全景和局部。在 `shared/blender/launcher.py` 命令中去掉 `--preview` 可渲染大图。输出位于 `output/models/兵器馆/鸣鸿刀/`。
