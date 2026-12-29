# WorldForge

一座用代码搭起来的三维数字展馆，收进历史里、传说里，以及一切值得多看两眼的东西。

<table>
  <tr>
    <td width="50%" align="center">
      <a href="models/兵器馆/越王勾践剑/README.md">
        <img src="assets/goujian.webp" alt="越王勾践剑（现存）" width="100%">
      </a>
    </td>
    <td width="50%" align="center">
      <a href="models/礼器馆/司母辛四足觥/README.md">
        <img src="assets/simuxin.webp" alt="司母辛四足觥（现存）" width="100%">
      </a>
    </td>
  </tr>
  <tr>
    <td width="50%" align="center">
      <a href="models/兵器馆/明·绣春刀/README.md">
        <img src="assets/xiuchun.webp" alt="明·绣春刀（复原）" width="100%">
      </a>
    </td>
    <td width="50%" align="center">
      <a href="models/兵器馆/鸣鸿刀/README.md">
        <img src="assets/minghong.webp" alt="鸣鸿刀（复原）" width="100%">
      </a>
    </td>
  </tr>
</table>

## 项目结构

```text
WorldForge/
├── models/        # 独立模型与场景（兵器馆、建筑馆、彩塑馆、礼器馆）
├── demos/         # 交互展品离线 HTML 导出入口（与 models/ 1:1 映射）
├── shared/        # 共用素材、组件与工具
│   └── blender/
│       ├── launcher.py     # Blender 自动查找、启动与单件菜单
│       ├── exhibit.py      # 展品预览、摄影环境和保存
│       ├── demo_export.py  # 高保真 Draco 离线单文件 HTML 导出核心
│       ├── gallery.py      # 典籍/礼仪复原展品的共用照明与材质
│       ├── bronze.py       # 礼器的青铜材质与锈蚀
│       └── relief.py       # 礼器的浮雕截面与纹饰路径
├── assets/        # README 展示预览图
├── scripts/       # 辅助脚本
├── output/        # 本地生成文件（不入 Git）
├── run_models.py  # 批量重建 models/ 下的 .blend 工程与预览
├── run_demos.py   # 按需/断点导出 demos/ 下的离线交互 HTML
└── AGENTS.md      # 开发协作约定
```

## 藏品示例

- **兵器馆**：[越王勾践剑](models/兵器馆/越王勾践剑/README.md)、[吴王夫差矛](models/兵器馆/吴王夫差矛/README.md)、[金银钿装唐大刀](models/兵器馆/金银钿装唐大刀/README.md)、[唐·陌刀](models/兵器馆/唐·陌刀/README.md)（仅复原版）、[明·永乐剑](models/兵器馆/明·永乐剑/README.md)、[乾隆孔纯腰刀](models/兵器馆/乾隆孔纯腰刀/README.md) 等。
- **礼器馆**：[司母戊鼎](models/礼器馆/司母戊鼎/README.md)、[司母辛四足觥](models/礼器馆/司母辛四足觥/README.md) 等。

更多作品见 [`models/`](models/)。

## 运行与开发

- **单件运行**：安装 Blender 后，在 VS Code 中直接运行作品目录下的 `build.py`（无需安装 `bpy`），生成文件自动输出至 `output/` 对应层级。
- **批量运行模型**：运行根目录 `run_models.py` 可重建全部 `.blend` 工程；支持 `--preview`、`--missing`、`--hall`、`--only`、`--list`。
- **批量导出交互 HTML**：运行根目录 `run_demos.py` 默认弹出极简选择菜单（避免误触发全量重烤）；支持 `--list`（查看状态与体积）、`--missing`（仅补跑未生成）、`--hall`、`--only`、`--restored` / `--existing`、`--all`。导出物位于 `output/demos/`，对应 `.glb` 位于同级 `glb/`。
- **启动器**：`shared/blender/launcher.py` 会自动从 `BLENDER_EXE`、记忆路径、`PATH` 及常见目录查找 Blender（未检测到时弹窗选择一次）；直接运行它可打开可选的单件交互菜单。
- **代码分工**：单件造型、纹饰与构图改各作品的 `build.py`；共用棚拍与保存改 `shared/blender/exhibit.py`；鼎与觥共用 `bronze.py` 和 `relief.py`，部分典籍/礼仪复原展品共用 `gallery.py`。
- **灯光与视角**：常规展品采用三点柔光，材质预览使用随视角调整的 `studio.exr`（关闭 World Space Lighting）；两版共用相同照明与构图。若打开时沿用了旧视图，可在「文件 → 打开」中勾选「加载界面」（Load UI）。

请保留仓库目录结构；生成的 `.blend` 可独立打开。其他工具作品不受此入口限制，技术栈按需选择。

## 许可证

原创程序代码及配套软件文档采用 [MIT](LICENSE)（署名 volcano-air）；第三方素材和衍生数据沿用各自原许可，见 [第三方素材与许可](THIRD_PARTY_NOTICES.md)。独立发布的艺术作品与生成文件以各自许可说明为准。
