**PASS。** `paper/` 通过本次指定的四项投稿引用检查。

| 检查项 | 结果 |
|---|---|
| IEEEtran 引用宏 | `main.tex` 使用 `IEEEtran` 文档类和书目样式。递归扫描 12 个 `.tex` 文件，正文中 46 处引用全部使用 `\cite{...}`，` \citep` 和 `\citet` 均为 0。 |
| 引用键双向匹配 | 39 个不同的引用键与 39 个 BibTeX 条目一一对应。缺失 0、未引用 0、重复书目键 0。`bib_lookup_report.json` 的 39 个键与书目完全一致，均标为 `VERIFIED`，`main.aux` 也记录了同一组键。 |
| 构建日志与本地链接 | 现有 `main.log` 中未定义引用和未定义交叉引用警告均为 0，并记录成功输出 15 页 PDF。检查的稿件源文件、书目、查证报告、日志及辅助文件中，`file:///` 链接为 0。 |
| `pel2012review` | Pel、Bliemer 和 Hoogendoorn 发表于 *Transportation*，第 39 卷，97–123 页，正式卷期年份为 2012，在线首发为 2011。[Springer 出版记录](https://link.springer.com/article/10.1007/s11116-011-9320-6) |

[2_related.tex](E:/Projects/skyguard-evacuation/paper/sections/2_related.tex:6) 在动态疏散流与滚动时域控制小节中，用单独的 `\cite{pel2012review}` 支撑车辆疏散出行行为建模的综述陈述。行人交互模型使用前面的独立引文组。该分组与 Pel 等人综述的范围相符。

本次独立复算了引用键并查阅了现有构建产物，外部出版记录核验覆盖 `pel2012review`。

```json
{
  "verdict": "PASS",
  "reason_code": "requested_citation_checks_passed",
  "summary": "IEEEtran 引用宏合规，39/39 个引用键与书目条目双向匹配，未定义引用和交叉引用警告均为 0，未发现 file:/// 链接，pel2012review 的元数据及相关工作分组核验通过。"
}
```