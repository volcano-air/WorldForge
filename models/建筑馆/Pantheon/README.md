# Pantheon · Roma

从入口向圆厅中心走，地上的圆盘与方格交替出现。站在中央圆盘上抬头看，墙体按八个方向开间，穹顶却按二十八等分组织。两套节奏在主轴上重新对齐。

本作以今日罗马万神殿（Santa Maria ad Martyres）的建筑空间为主。阿格里帕的题铭、哈德良时期的建筑和后来教堂的陈设属于不同历史层次。609 年奉献为教堂，阁楼层的窗与壁板采用 1757 年 Paolo Posi 改造后的主要样式。山花内原有的青铜装饰已经佚失，模型保留空山花。

## 构建和观看

从 WorldForge 根目录运行。推荐 Blender 4.3.2，可通过 `BLENDER_EXE` 指定程序路径。

```sh
python models/建筑馆/Pantheon/build.py
python models/建筑馆/Pantheon/build.py --preview
python run_all.py --list
```

默认保存 `output/models/建筑馆/Pantheon/Pantheon.blend`。加 `--preview` 会渲染较小的 PNG。使用仓库的随视角棚拍材质预览，正式渲染用 Cycles 和独立灯光。模型以米计，圆厅地心为原点，门廊位于负 Y 侧。选中相机后用 Ctrl + 小键盘 0 切换。

| 相机 | 观察点 |
| --- | --- |
| Rotonda、Calotta | 完整体量、砖砌圆筒、卸荷拱、环形台阶与铅皮接缝 |
| Pronao、Dedica、Portale | 科林斯柱廊、两层铭文、门廊下的木构与青铜门 |
| Interno、Abside | 由入口望向主祭坛、壁龛与地坪 |
| Oculo | 中心垂直仰视，建议正方形构图 |

## 依据与取舍

- [罗马国家博物馆管理机构，Historical background](https://direzionemuseiroma.cultura.gov.it/en/pantheon/historical-background/)给出圆厅内径和通高各 43.30 米、顶孔直径约 9 米、灰色与粉色花岗石科林斯柱 16 根、双扇青铜门总宽约 4.90 米、高 7.53 米。依此设置空间尺度和门廊柱列，圆厅周围交替布置四个矩形和三个半圆形礼拜空间，间置八座小神龛。排水孔按记载的 22 处在地面示意。
- [The Linked Geometries of the Roman Pantheon and Hadrian’s Serapeum in Tivoli, Part I](https://doi.org/10.1007/s00004-025-00843-x) 的图 3 和平面讨论提供柱位、圆厅分区与五圈各 28 格的依据。不同研究中柱心、墙面和设计圆的直径各有基准，本作采用上列机构公布的内径。每格以球面坐标逐层退进，天窗从内壁贯通屋面。
- [The Pantheon: From Antiquity to the Present，导论](https://api.pageplace.de/preview/DT0400.9781316121054_A24851427/preview-9781316121054_A24851427.pdf#page=39)记载 10 罗马尺见方的石板和 3 尺宽的分隔带。按每尺 0.296 米折算，以中央圆盘为起点铺设，石种和纹路位置作艺术配置。
- [Davies、Hemsoll、Wilson Jones，The Pantheon: Triumph of Rome or Triumph of Compromise?](https://moodle2.units.it/pluginfile.php/392819/mod_folder/content/0/Pantheon-Triumph%20of%20Rome%20or%20Triumph%20of%20compromise%20%281987-Davies-Hemsoll-Wilson%20Jones%29.pdf)讨论门廊、后方较高山花和筒墙檐线的关系。[柱身研究](https://www.topoi.org/wp-content/uploads/2014/07/Decoding-the-Pantheon-Columns.pdf)提供柱身收分参照。模型按前排灰、内排粉的方式分组，没有逐柱复原历代更替。门廊主铭文写作 `M·AGRIPPA·L·F·COS·TERTIVM·FECIT`，下方两行修缮题记参考 [CIL VI 896 释文](https://www.livius.org/pictures/italy/rome/rome-pantheon/pantheon-03-facade)，采用规整分词和自绘几何字形。
- 建筑细部另参照 Mark Wilson Jones，《Principles of Roman Architecture》（Yale University Press，2000）、William L. MacDonald，《The Pantheon: Design, Meaning, and Progeny》（Harvard University Press，1976；2002 修订版）与 Kjeld de Fine Licht，《The Rotunda in Rome: A Study of Hadrian’s Pantheon》（Copenhagen，1968），据此完善山花橡叶花环与雄鹰锚孔布局、门廊两侧半圆壁龛（大理石护壁、叠层券脸、凹格半穹与雕像基座）、过渡体砖墙与檐线、筒墙双圈砖砌卸荷拱与带铜格栅通气窗、铅皮穹顶接缝与顶孔青铜压环、屋面陶制平瓦与筒瓦（tegulae / imbrices）、以及 1757 年 Paolo Posi 风格阁楼窗与室内 24 槽凹槽柱身。

凹格的退深与边框曲线、屋面接缝、卸荷拱分砖、柱头叶片、侧龛饰面和山花锚孔均为观察与文献后的拟写。阁楼层局部考古复原段、墙内通道和地下部分从略。小神龛、主祭坛、两侧大理石立像及半穹花饰作空间与材质概括，未逐件复制其中的画像、雕像、墓葬或宗教器物。排水孔、部分外墙小窗为表面细节。台基外围以低矮石灰华踏步与程序化玄武岩碎石广场（sampietrini）渐隐至中性棚拍地平线。光斑由真实开孔和定向光产生，另设反射补光，未按某个日期推算日照。

全部网格、铭文字形和材质由脚本生成，未嵌入外部照片、字体或扫描数据。源码遵循仓库 MIT 许可。
