# 三尖两刃刀 · 杨戬

“铁棒赛飞龙，神锋如舞凤。”[《西游记》第六回](https://zh.wikisource.org/wiki/西遊記/第006回)把二郎真君与孙悟空的交锋写成一龙一凤。这里把两翼的银光排成凤翎，沿靛青纹路向中峰收拢。书中真君穿的一领淡鹅黄，到了这件展品上，化为月白长杆旁的两束丝穗。

## 题名与形象

[《封神演义》第五十五回](https://zh.wikisource.org/wiki/封神演義/卷055)写杨戬追怪入石穴，见到一口“三尖两刃刀”，本作题名取自这里。[第九十六回](https://zh.wikisource.org/wiki/封神演義/卷096)又简称“三尖刀”。《西游记》第六回咏二郎真君用“三尖两刃枪”，叙事中另称“三尖两刃神锋”。两书的称谓和故事各有来历，展品借用了这两种文学形象。

[台湾历史博物馆藏木雕二郎神像](https://collections.nmth.gov.tw/CollectionContent.aspx?a=132&rno=2004.028.1056)绘有额上第三眼，手持三叉尖枪。这里取神像的额眼作中心纹饰。三峰轮廓、配色和纹样都是艺术构想。这件神话展品仅设复原版，无可据以实测的历史原件。

## 生成

在仓库根目录运行，需安装 Blender。展品使用任意画面单位，造型、纹饰与材质均由代码生成。

```bash
python models/兵器馆/三尖两刃刀/build.py
python models/兵器馆/三尖两刃刀/build.py --preview
python models/兵器馆/三尖两刃刀/build.py --preview --detail
```

依次生成复原版工程、全景预览和三尖局部。输出位于 `output/models/兵器馆/三尖两刃刀/`。如需大图，通过 `python shared/blender/launcher.py models/兵器馆/三尖两刃刀/build.py` 启动，可加 `-- --detail` 选择局部。
