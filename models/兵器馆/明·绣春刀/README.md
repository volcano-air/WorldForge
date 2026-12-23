# 明·绣春刀

复原版取意于明代朝仪。绀地上让细密的菱花直抵两端，金色的缠枝花随刀的弧线回转。护手上的莲瓣从侧面展开，照应锦地上疏落的团花。

[《明史》卷七十六·职官五](https://zh.wikisource.org/zh/明史/卷76)记载锦衣卫在典礼中“服飞鱼服，佩绣春刀”。仪仗的设色参考国立故宫博物院藏[《明人画出警图》](https://theme.npm.edu.tw/selection/Article.aspx?sNo=04001151)。具体轮廓和花纹是艺术推想，画卷只作时代风格参考。

## 生成

在仓库根目录运行，使用已安装的 Blender。造型、纹饰与材质均由代码生成。

```bash
python models/兵器馆/明·绣春刀/build.py
python shared/blender/launcher.py models/兵器馆/明·绣春刀/build.py -- --preview
python shared/blender/launcher.py models/兵器馆/明·绣春刀/build.py -- --preview --detail
```

第一条只生成复原版工程，后两条分别渲染全景和局部。在 `shared/blender/launcher.py` 命令中去掉 `--preview` 可渲染大图。输出位于 `output/models/兵器馆/明·绣春刀/`。
