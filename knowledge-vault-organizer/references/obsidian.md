# Obsidian Reference

## Layout

Use a small hub-and-hierarchy structure:

- `00_首页.md` is the entry point.
- `00_导航/主题总览.md` summarizes all topics.
- In questionnaire/custom taxonomy mode, generated topic pages live under the user-approved visible tree, for example `10_学习文件/10_FAU课程/*.md`, `20_工作文件/*.md`, and `30_个人资料/10_行政申请租房证件/*.md`.
- In legacy flat mode, `10_主题/*.md` contains one generated topic page per inferred lower-level topic. Prefer the hierarchical layout for new vaults.
- `90_系统/` contains machine-readable manifests, state, OCR cache, copied source files, and vision queues.

Keep source material out of Markdown pages except in `copy` mode. In `index` mode, link with `file://` URLs so large folders are not duplicated.

## Links

- Use short wikilinks for generated notes: `[[主题总览]]`, `[[00_首页|首页]]`.
- Avoid `../` wikilinks; they are harder for Obsidian graph parsing.
- Markdown file links can be absolute `file://` links in index mode or relative links to copied files in copy mode.
- Escape `[` and `]` in Markdown link labels.

## Generated Sections

Generated Markdown should use stable ownership markers:

```markdown
<!-- KVO:BEGIN AUTO -->
generated tables, summaries, and links
<!-- KVO:END AUTO -->
```

When regenerating, replace only the marked region if it already exists. Preserve all manual text before and after the markers.

## Graph Hygiene

Every generated topic page should link back to `[[00_首页|首页]]` and `[[主题总览]]`. The home page should link to `[[主题总览]]` and system manifests. This creates a connected graph without forcing every file into a node.

If graph settings are changed, keep the edits conservative:

- hide unresolved nodes when generated notes rely on external file links
- show arrows only if the user likes directional navigation
- avoid changing unrelated Obsidian settings

## Manifest Policy

Write complete file inventory to `90_系统/完整文件清单.csv`. Include:

- topic
- top_category, usually `10_学习文件`, `20_工作文件`, `30_个人资料`, or `需要确认` in questionnaire/custom taxonomy mode
- subtopic
- document role
- classification confidence
- classification reason
- kind
- relative path
- absolute path
- size
- modified time
- storage mode
- link target
- OCR status
- summary

Do not expand huge directories into giant Markdown tables when a CSV is more readable.
