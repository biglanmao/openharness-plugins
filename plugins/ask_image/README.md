# ask_image

OpenHarness 工具插件：就图片内容回答一个具体问题，适合读取报错、按钮文案、表格等定向信息。

继承内置 `image_to_text` 的图片加载、视觉模型调用与只读语义，只把「描述这张图」换成
「回答这个问题」。

## 使用

```text
ask_image(
  image_path="screenshot.png",
  question="这个错误弹窗写了什么？",
  context="CI 失败日志截图，请按 JSON 输出 {error, line}"
)
```

参数：

- `image_path` / `image_data`：二选一，本地图片路径或 Base64 数据
- `question`：要回答的问题
- `context`：可选，补充背景或输出格式
- `media_type`、`max_tokens`：与 `image_to_text` 相同

## 配置

需要先在 OpenHarness 设置里配置视觉模型：`vision.model` 与 `vision.api_key`。

## 安装

在仓库根运行：

```bash
./scripts/install.sh --only ask_image
```

安装后启动 `oh`，运行 `/plugin` 或 `/reload-plugins` 确认已加载。
