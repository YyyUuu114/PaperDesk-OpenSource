# Changelog

## 2.4.3

- 更新中英文首页的工作区截图，整理版本、构建和发行说明。
- 重新生成 UnicodeMath 公式转换组件，去除打包路径中的环境信息，保持转换逻辑和依赖版本不变。

## 2.4.2

- 中英文首页加入 PaperDesk 标志，便携包中的说明也可离线显示。
- 在首页、使用说明、隐私页和 AI 安装指南补充文件损坏、AI 意外操作和密钥泄露风险，以及备份、用量监控和密钥轮换建议。

## 2.4.1

- 确认窗采用与主窗口一致的灰蓝色单行标题栏，长说明按可用高度滚动。按回车或 Esc 仍可取消发送。
- 在当前 Windows 用户下记住已同意的聊天保存和发送范围。重启或更新后保留选择，新的范围和受保护文档仍会询问。可从「＋ → 聊天隐私」重置首次确认或开启逐次核对。
- 重新打开聊天只恢复消息。需要跨页检索时，请在当前会话中重新附上「整个 PDF」或「MD」，以免历史文件擅自扩大检索范围。
- 修正发行构建的 Python 版本检查，使运行库与随附许可及源码清单一致。

## 2.4.0

- 增加聊天隐私菜单、临时聊天、暂停自动保存、删除当前记录和清除索引。首次创建明文记录前提示保存位置。
- 发送文档资料前核对接收方和范围。受保护文档需要单独授权。增加隐私与开源许可查看入口。
- 清理已停用的词典文件，保留在线释义。更新使用说明、部署指南、第三方源码清单和 CycloneDX 物料清单。

PaperDesk uses three-part versions. `VERSION` is the single source for the application, executable metadata and release filenames. Published versions are immutable: subsequent changes get a new version.

Historical entries below describe earlier delivered prototypes; they do not imply that those prototypes had Git tags or reproducible source snapshots.

## 2.3.8 — 2026-12-19

- 在线更新仅匿名读取指定开源仓库的公开正式版本，移除 GitHub Token 输入和凭据管理。未公开、无可用版本或公开版本较旧时提供相应提示，保留本地安装和回退。

## 2.3.7 — 2026-12-16

- 侧栏发送整个 PDF 时检查扫描图和分片图片。支持 PDF 的视觉模型使用高清模式读取图片为主的文档，提前估算用量。整份图文附件超限时提示调整范围，避免悄悄改发文字摘录。
- 纯文字模型遇到图片为主的 PDF 会在联网前停止并保留提问，仍可明确选择仅发送 MD。附件菜单增加 Windows 文字识别和框选公式入口，历史记录区分仅文字、摘录和受阻的附件。

## 2.3.6 — 2026-12-15

- Continuous reading now tracks the entire PDF in the vertical scrollbar, including mixed page sizes, zoom, and side-by-side translation.
- Support smaller Windows Snap layouts with collapsible side panels and scrollable toolbars. Preserve the system's proposed window rectangle when dragging from maximized mode.

## 2.3.5 — 2026-12-11

- Restore opaque flat surfaces on AI menus, the highlighter menu and text selection toolbars. Keep existing motion and page feedback.

## 2.3.4 — 2026-12-11

- Restore flat buttons, sidebar tabs and static chat bubbles. Keep the textured popup surfaces, animated reference tags, page transitions and save feedback.

## 2.3.3 — 2026-12-11

- Add subtle feedback for object selection, thumbnail reordering, page turns, sidebar motion, chat tags and the synchronized scrolling lock. Undo and redo briefly outline local changes when the page previews match.
- Unify focus indicators and add translucent, textured surfaces to compact popups.

## 2.3.2 — 2026-12-11

- Add a drawn check on successful saves, tactile button states and a brief spring on new chat bubbles. Use subtle paper edges, inset fields and translucent selection controls to separate the document from the workspace.

## 2.3.1 — 2026-12-09

- Choose the page, whole PDF or Markdown and enable editing from the same chat menu. Each approved proposal updates the open document in place. Switching the save target invalidates outstanding edit permission.

## 2.3.0 — 2026-12-09

- Add optional PDF editing tools in AI chat. Review each proposed change before applying it to the current page. Highlights, notes, text boxes, local images and formulas share the normal PDF undo history and leave a receipt in the conversation.

## 2.2.25 — 2026-12-09

- Repair legacy PaperDesk desktop shortcut icons using the stable launcher and align the AI sidebar surfaces with the paper palette.

## 2.2.24 — 2026-12-09

- Keep keyboard focus visible on the ribbon while using the sliding underline.

## 2.2.23 — 2026-12-09

- Restore the sliding, gently rebounding underline on the main ribbon using the current ink-green accent.

## 2.2.22 — 2026-12-09

- Give the active ribbon tab a deeper sage-grey fill and a thin outline that follows the selection immediately. Keyboard focus has a distinct darker edge.

## 2.2.21 — 2026-12-08

- Deliver the paper-tone reading interface with packaged verification of its compact 72-pixel ribbon. Version 2.2.20 was a build candidate.

## 2.2.20 — 2026-12-08

- Use warm paper tones and quiet, filled control states across the reading workspace. Interface text uses the locally installed Noto Sans SC when available, with lighter emphasis and system fallbacks.

## 2.2.19 — 2026-12-08

- A single click outside a selected image in the document view clears its selection, including in the page margins during continuous scrolling.

## 2.2.18 — 2026-12-08

- Select a PaperDesk formula to edit its saved source, preview changes and apply them directly in the right sidebar. Quick formula insertion also previews and confirms in the sidebar.

## 2.2.17 — 2026-12-08

- Give the text editor the remaining height of the editing sidebar. OCR results show up to three rows and scroll independently. Add quick formula editing in the same sidebar.

## 2.2.16 — 2026-12-08

- Hover over the highlighter in the editing ribbon to choose freehand, straight line or filled rectangle. Each shape has its own icon. Text-selection highlighting keeps its existing behavior.

## 2.2.15 — 2026-12-03

- Open edit-protected PDFs in read-only mode from the password dialog. Documents protected by an opening password still require that password for reading.

## 2.2.14 — 2026-12-02

- Keep ribbon commands at their final colors throughout tab changes while the tab indicator slides.
- Align the chat composer's corner buttons, icons and insets at narrow and wide sidebar sizes. Draw chat menus at their final opacity with a rounded selection highlight.

## 2.2.13 — 2026-12-01

- Refine sidebar opening, editor and AI tab selection, and chat menu feedback. Keep controls immediately usable and follow the system animation preference.

## 2.2.12 — 2026-12-01

- Keep text selection controls at a consistent screen size while zooming the PDF.
- Improve launch feedback, soften the blue-gray window palette, and add brief transitions to ribbon tabs and notifications.

## 2.2.11 — 2026-11-26

- Follow embedded PDF links to their destinations, including linked references. Web links show their address for confirmation before opening in the system browser.

## 2.2.10 — 2026-11-26

- Keep available page previews visible during navigation, edits and saves in continuous view. In side-by-side translation, reuse the destination page preview while its new layout is rendering.

## 2.2.9 — 2026-11-26

- Simplify the chat attachment menu to four illustrated actions. Use rounded popups for attachments, model selection, usage and API settings.

## 2.2.8 — 2026-11-26

- Use a gauge for usage and an upward arrow for sending messages in the AI sidebar.

## 2.2.7 — 2026-11-26

- Allow native text to use available blank space after font changes or partial formatting. Edits that would overlap the next paragraph retain their draft.

## 2.2.6 — 2026-11-26

- Preserve surrounding text when editing native PDF paragraphs on densely typeset pages.
- Read identifiable two-column prose in column order in Markdown exports and full-document Markdown chat attachments.
- Speed up translated-page composition on dense papers and preserve more translated text in its original column.

## 2.2.5 — 2026-11-26

- Move synchronized scrolling to a centered lock on the translation divider, with distinct linked and independent states and a status tooltip.

## 2.2.4 — 2026-11-26

- Keep the open usage popup inside a narrow screen when new costs arrive.

## 2.2.3 — 2026-11-26

- Compact chat model selection, usage and send controls; keep selection tags horizontally scrollable.
- Improve selection toolbar placement, image and OCR actions, comment confirmation and current text color indicators.
- Show the search match position beside the query and distinguish linked and independent translation scrolling.

## 2.2.2 — 2026-11-26

- Open individual chat selection tags at their source location. Add a PDF comment or remove the selected tag from the document view.
- Show the new-chat and import actions in the center of an empty chat.

## 2.2.1 — 2026-11-26

- Display page attachments and selection counts as separate chat tags. Session actions are available from the composer’s plus menu.

## 2.2.0 — 2026-11-26

- Choose a provider and model from the chat composer. API setup and model management share a menu. Left- and right-aligned chat bubbles distinguish speakers without repeating their names.
- Drag a selection on the page to highlight its area, convert a formula or attach the region to a reading question. Text-selection tools use icons with small delayed hints.

## 2.1.0 — 2026-11-25

- The reading sidebar supports threaded questions, model selection, usage, API settings and custom models. Attach the current page, a PDF or its Markdown text from the composer.
- Reading conversations are saved as Markdown beside their PDF. Text selections can be attached to questions, with local page references for document-wide questions. Follow-ups reuse recent turns and relevant translations.

## 2.0.1 — 2026-11-25

- Choose visited pages or the full document in the translation cost dialog. Both modes start with continuous scrolling off and restore the previous setting on exit. A bounded cache reuses typeset pages and refreshes pages affected by annotations.
- Turning continuous scrolling on shows adjacent pages in both panes. Recently typeset pages return immediately from memory, and older cached previews decode in the background.

## 2.0.0 — 2026-11-25

- Add side-by-side Chinese translation with API cost confirmation, aligned PDF page layout, linked selection and highlights, independent scrolling and an adjustable divider.
- Simplify both text selection toolbars by removing offline lookup and hover tips.

## 1.11.1 — 2026-11-25

- Improve legibility of compact feedback with rounded surfaces, lighter backgrounds and stronger text. Apply the same treatment to recognition, formula and translation alerts.

## 1.11.0 — 2026-11-25

- Use distinct tooltips, completion toasts, persistent alerts, anchored confirmations and modal decisions across the editor. The installer now shows progress outcomes in its own window.

## 1.10.10 — 2026-11-25

- Shorten canvas, toolbar and panel hints while retaining tool names, progress and recovery actions.

## 1.10.9 — 2026-11-25

- Press Delete to remove the selected image or text box on the canvas. Undo restores the object at its original layer.

## 1.10.8 — 2026-11-25

- Select and move individual pictures and text boxes in layouts with overlapping images, nearby rules or frames.
- Select a complete equation across multiple text boxes for a single OCR preview and replacement.

## 1.10.7 — 2026-11-23

- Recover mathematical Unicode characters from embedded fonts when selecting and copying formulas with incorrect PDF text mappings.

## 1.10.6 — 2026-11-23

- Correct residual strokes when replacing a recognized formula in place.
- Use the Text Box tool to select and adjust existing text or draw a new box on blank space.

## 1.10.5 — 2026-11-23

- Improve in-place formula replacement for PDF selections and editable text boxes. Fit the rendered equation to the selected area while preserving nearby content.

## 1.10.4 — 2026-11-23

- The formula recognition dialog offers a blue 原文替换 button for replacing the selected equation and a white 新建插入 button for adding the result on a new page.

## 1.10.3 — 2026-11-23

- Convert selected text to an editable equation with the Σ button in the floating toolbar.
- Improve equation conversion next to body text and punctuation while preserving surrounding content.

## 1.10.2 — 2026-11-20

- Restore rounded scrollbar thumbs with borderless gray arrows and keep the full arrow hit areas.
- Use a Chinese color picker for text and formulas with matching PaperDesk controls.

## 1.10.1 — 2026-11-20

- Make the up and down arrows on vertical scrollbars easier to see and click in the PDF view and sidebars. Restore single-step arrow buttons on the ribbon's horizontal scrollbar in narrow windows.

## 1.10.0 — 2026-11-20

- Use F11 for fullscreen editing. Escape or F11 returns to the previous window state.
- Present the PDF from the first page with F5, or the current page with Shift+F5. Slides fit the screen and support keyboard, mouse and wheel navigation.

## 1.9.1 — 2026-11-20

- Redesign the ribbon, quick tools and editor actions with a flatter visual hierarchy and explicit keyboard focus and selection states.
- Restyle the text selection and formatting controls, formula editor actions, and AI and OCR controls.
- Keep keyboard focus on selected PDF text or the inline editor after clicking its floating copy action.

## 1.8.4 — 2026-11-20

- Choose Save As, Save a Copy, or Continue Editing when the original PDF moves, changes externally or cannot be overwritten.
- Keep the same pages selected after moving them. When every page is selected for deletion, choose a page to keep by making it current, or add a blank page to a single-page document.
- Drag to highlight when selected text has no exact coordinates. Open the relevant connection settings from supported AI and OCR error states.

## 1.8.3 — 2026-11-20

- Move Insert Text Box to the always-visible quick toolbar. Use the chevron beside Find Next to collapse or restore the ribbon and its selected tab.

## 1.8.2 — 2026-11-20

- Select, move and resize the bitmap on supported raster PDF pages while preserving its rectangular clip and the separate page background.
- Select the topmost independently drawn native image in an overlap and replace the selected placement, including when two placements have identical bounds.

## 1.8.1 — 2026-11-20

- Convert selected native PDF formulas to editable LaTeX using the sidebar OCR action. Include the dedicated PDF document icon.

## 1.8.0 — 2026-11-20

- Export the whole document to UTF-8 Markdown with page headings and available OCR text.
- Scroll continuously across page boundaries by default. The status bar can switch back to single-page navigation.
- Extend a selection across aligned text blocks in the same column and resolve competing text hits using glyph geometry.
- Protect adjacent graphics and overlapping text during native formula replacement. Verify retained glyphs and paths before committing the edit.

## 1.7.5 — 2026-11-16

- Open the application at a centered 16:9 size, up to 1440×810 logical pixels, shrinking to fit the startup screen work area while keeping manual resizing available.

## 1.7.4 — 2026-11-16

- Default the reading assistant to DeepSeek Flash on first use, and retain user-selected providers, per-provider models and budgets, context/output limits, cache, content selections and manual pricing across restarts.

- Persist AI OCR backend, model, local paths, image size and budget preferences across restarts; report settings write failures. API keys remain separately protected by Windows Credential Manager.
- Translate the native preview scrollbar context menu into Chinese while preserving its navigation actions.

## 1.7.3 — 2026-11-15

- Shorten original-notice file paths while retaining all original bytes and upstream locations in the source index, avoiding the installer path-length regression found during 1.7.2 acceptance.
- Check Windows legacy path limits before extracting any payload. An unsupported installation path now asks for a shorter directory without changing the existing version, rather than reporting a damaged ZIP.

## 1.7.2 — 2026-11-15

- Complete versioned upstream source and original license/NOTICE inventories for the Windows runtime, installer, formula libraries and fonts; add checksum verification and a separate third-party source supplement.
- Exclude unrelated OpenSSL DLLs collected from the build machine's PATH; retain CPython OpenSSL and use Windows Schannel for Qt TLS.
- Make Microsoft's official Visual C++ v14 x64 runtime an external prerequisite instead of redistributing its DLLs inside the application, launcher and installer.
- Document library rebuilding and LGPL replacement rights, exact formula dependency versions, and the source provenance of software OpenGL. Keep the open-source preparation repository private and offline OCR weights separate.

## 1.7.1 — 2026-11-15

- Add cancellable AI OCR configuration validation with animated waiting and elapsed time. Local validation actually loads the model; cloud validation recognizes a small synthetic image through the shared spending controls without sending the current document. Changing settings invalidates previous results.
- Prepare an independent open-source distribution with an explicit public source inventory, matching build/source archives and setup documentation. Keep offline OCR weights, Python environments, caches and private development material out of the release.
- Make the optional OCR installer discover an existing Python 3.13 x64 installation and support user-selected runtime directories. Preserve pinned dependencies, the pinned model revision and offline inference behavior.
- Point online updates to the new PaperDesk-OpenSource repository, support anonymous public reads and retain authenticated private access, integrity checks, cancellation and local update/rollback.
- Prepare zipped Tcl/Tk resources during application builds and run packaged smoke checks; document source builds, OCR configuration and redistribution notices.

## 1.7.0 — 2026-11-15

- Keep released highlighter strokes visible until their matching PDF frame arrives. Reuse idle render workers, run bounded font analysis after page display, and prioritize page requests over background analysis without lowering render resolution.
- Use a gray page transition and prevent editing before the new page is displayed. Preserve document, revision and page checks for delayed frames, selections and OCR results.
- Replace hand, typing and OCR modes with compact icons. Place the AI output expand icon inside the lower-right corner, show the current cache-read percentage inline, and shorten tooltips and product messages.
- Balance default sizes for newly inserted Chinese or English text using the page's dominant script and measured glyph height. Apply a suggestion only once; preserve explicit sizes, existing text, mixed text and mathematical content.
- Add independent AI OCR settings for local recognition or supported OpenAI/DeepSeek vision models. Use bounded structured responses, encrypted key storage, shared provider spending limits and a cancellable worker for region and formula image recognition.
- Improve local AI OCR inference on supported CPUs with guarded native BF16 execution; retain the FP32 fallback, existing model files and recognition resolution. Startup and recognition remain separate visible stages.

## 1.6.0 — 2026-11-15

- Paste clipboard images directly into the page canvas and adjust image position and size with object handles. Preserve image edits through undo and saving.
- Add a visible blank-page command beside the thumbnail list and Ctrl+Shift+N. New pages follow the current page dimensions.
- Expand AI page explanations into a movable, resizable output window while retaining the same reading content and formula rendering.
- Add text font, weight, italic, underline, strikethrough and quick color controls with persistent selection formatting. Keep point sizes fixed when resizing text boxes, wrap lines and grow the box within page bounds.
- Recover uncommitted rich-text drafts with their formatting, selection and text-box bounds; protect style-only changes during navigation and shutdown.
- Reorder word-explanation context for reusable request prefixes and report cache-read token ratios from actual returned usage, separately from request counts.

## 1.5.0 — 2026-11-12

- Show animated activity, explicit stages and elapsed time while AI and OCR work. Distinguish local OCR service startup from recognition; keep cancellation visible until the owned task finishes. Preserve actual page progress for Windows OCR.
- Paste a formula screenshot directly into the existing formula source editor. Recognize it with local Xiaomi OCR, review the generated LaTeX and preview, and insert only on explicit confirmation. Preserve Office/text paste, undo, cancellation and stale-result protection.
- Render LaTeX equations within AI page explanations using the existing offline formula engine. Preserve ordinary text selection, source-aware copying and original text when an equation cannot be rendered.
- Correct single-character superscript placement on accented variables without changing original formula source or installing new renderer dependencies.

## 1.4.4 — 2026-11-12

- Move AI page rendering, PNG preparation, credential loading and HTTP requests into an owned process. Page explanation, word translation and connection tests no longer disable the editing workspace while waiting.
- Add visible request stages, elapsed time and cancellation. Bound preparation to 45 seconds and network waiting to 120 seconds within a 150-second overall deadline, including slow streams; cancel and dispose failed workers without automatic retries.
- Verify clean source fingerprints and lease existing modified-document snapshots. Preserve original PDF rendering, release source handles before network waiting, and isolate cancelled or stale responses from new documents and reading sessions.
- Preserve context caching, output limits and provider-specific pricing. Cancellation before permission to send makes no API request; cancellation or timeout after submission preserves unknown-usage budget protection.
- Check AI components before starting and handle missing files, malformed worker output and shutdown without a modal error blocking normal reading or saving.

## 1.4.3 — 2026-11-11

- Refresh all five ribbon tabs with flat vector icons and short labels. Remove idle button cards and borders, and separate command groups with subtle lines while preserving all 36 commands and the compact 76-pixel ribbon height.
- Render toolbar icons at the display's actual pixel density; preserve visible hover, pressed, checked, disabled and keyboard-focus states. Keep full command descriptions and existing shortcuts in tooltips.
- Retain keyboard access, existing tool exit behavior and editing drafts when clicking view controls. Keep the previous release's animated sidebars and wheel navigation.

## 1.4.2 — 2026-11-11

- Add persistent edge buttons to collapse and expand both sidebars with reversible width animations. The main preview adjusts smoothly; expanding restores the previous sidebar width and preserves editing drafts, selections, zoom and reading content. Opening an editing/AI panel also expands the right sidebar.
- Coalesce preview rendering across simultaneous sidebar animations, retaining the existing page bitmap during motion and requesting the final resolution after layout settles.
- Enable mouse-wheel page navigation in the main preview. Scroll enlarged pages within the page first, then move to the adjacent page at the edge; open the previous page at its bottom and the next page at its top. Ctrl+wheel zooms, while horizontal scrolling, active editing drafts and ongoing drags do not trigger page turns. Coalesce high-resolution gestures to avoid accidental multi-page jumps.

## 1.4.1 — 2026-11-11

Version 1.4.0 was an unpublished local build candidate. Final review added the owner-password prompt when recovering an encrypted PDF with an empty user password and restricted editing permissions. Its candidate tag and archives remain unchanged and were not installed on the user's machine or published.

- Add per-user Windows DPAPI encrypted recovery checkpoints for modified PDFs and unapplied editing drafts. Capture draft changes every second and publish complete document generations atomically; show the last completed checkpoint and failures. Recover to a new document that requires Save As, with unapplied drafts kept separately for review/copy. Never store PDF passwords or API keys in recovery records.
- Handle Windows session-ending and suspend notifications without committing drafts or displaying a modal save question. Ordinary document switching waits for draft protection and stops if it fails. Recovery remains best effort during a forced reboot: changes after the last completed checkpoint, documents above the 512 MiB recovery limit, and disk/hardware failures cannot be guaranteed.
- Bound renderer startup/job timeouts and OCR pipe writes, detect dead or malformed OCR workers, clean temporary inputs, and report low-memory and missing-component failures with retry support.
- Check release components before startup and affected feature use, and provide a full SHA-256 installation check. Missing optional OCR/formula files do not disable PDF saving. Treat missing OCR resources as smoke-test failures.
- Safely upgrade the fixed launcher with a verified atomic replacement and an untouched backup, retaining previous application versions and rollback. Use this release's Setup with the existing-installation upgrade option to migrate a pre-1.4 launcher.
- Validate save/recovery transactions using real child-process termination at write, flush, validation and replacement boundaries; exercise simulated disk, memory, protocol and component-quarantine faults in isolated fixtures.

## 1.3.3 — 2026-11-11

- Compact the editing sidebar to an approximately five-line text editor, with long text and OCR results scrolling inside their own controls. Keep the editing and OCR actions visible in narrow sidebars and shorter windows.
- Integrate window controls into the navy application header and remove the separate Windows title bar. Preserve system window movement, resizing, maximize/restore and the existing unsaved-document close protection.

## 1.3.2 — 2026-11-11

- Combine the AI provider/model and connection controls into compact rows. Move key management and output limits into the collapsible settings area, place page context and send/clear controls side by side, and give more space to reading results at narrow sidebar widths and high DPI.
- Add a Windows OCR start button beside the editing panel's OCR results. Distinguish recognition from adding the resulting searchable text layer, with a clear explanation when the latter action is unavailable. Preserve the existing offline recognition engine and original page appearance.

## 1.3.1 — 2026-11-11

Version 1.3.0 was an unpublished local build candidate. Upgrade validation found unused Qt QML resources with overly long Windows extraction paths; 1.3.1 includes only the JavaScript engine's required libraries. The candidate archive remains unchanged and was not installed or uploaded.

- Add offline LaTeX, presentation MathML and Microsoft UnicodeMath equation input, structure templates and vector preview. Persist formula source inside the PDF for editing after save/reopen; use local Xiaomi formula OCR to draft safely isolated original formulas before explicit replacement.
- Keep formula rendering in a cancellable process. Preserve source documents on errors, unsupported structures and unsafe replacement regions; retain original-text math guards.
- Add frame dragging and eight resize handles for new text drafts and saved PaperDesk text objects. Move and proportionally scale supported original PDF text blocks through their original PDF operators, preserving mixed fonts and glyphs; reject blocks that cannot be isolated safely.
- Improve line-start character hit testing and continuous selection. Keep selection toolbars outside neighboring text lines and prevent left-margin selection from accidentally submitting a draft.
- Populate official OpenAI USD and DeepSeek CNY pricing presets checked on 2026-11-11, including cache usage, returned OpenAI service tier and estimated DeepSeek peak/off-peak periods. Display each call's estimated fee in word translation, page explanation and connection tests; keep currency budgets and totals separate and missing usage explicitly unknown.

## 1.2.0 — 2026-11-11

- Warm the local Xiaomi model in the background on entering OCR Region mode and reuse the loaded process for subsequent regions. Recognize automatically after drawing, cancel obsolete requests, and unload idle sessions.
- Place recognition progress, results and retry/copy/export actions beside the selected region. Remove model-specific outer wrappers while preserving mathematical delimiters and Markdown table content.
- Size sidebar thumbnails and their rows from each page's actual rotated aspect ratio, including mixed portrait and landscape documents.
- Extend the blue header and toolbar across the window; start the right sidebar below the controls, aligned with the preview area.
- Store API keys with the current user's Windows Credential Manager. Show configuration status instead of retaining or refilling a password field; obtain keys only for requests and remove provider-key caches from the interface.

## 1.1.0 — 2026-11-11

- Add an original navy PD icon with multiple raster sizes for high-DPI windows and Windows executables. Shorten interface labels and remove development-only explanatory copy.
- Add persistent Hand, Type and Region modes. Pan without selecting text, keep the existing glyph-based caret/selection, or retain a page-coordinate OCR rectangle; one-shot annotation tools return to the previous basic mode.
- Keep Windows OCR for full-page or whole-document recognition with positions. Run Xiaomi OCR only on an explicitly selected region, with rotated-page and CropBox-aware crops; discard results when their document, revision or selection is obsolete.
- Separate concise selection meanings (two fields of up to 80 characters, 512 output tokens) from fuller page explanations (up to 1200 characters, 2048 output tokens). Share a fixed system prefix and message structure while isolating page-reading history by document, provider and model.
- Preserve page-image reuse, reported cache usage and cost controls. This version uses the existing 1.x update and rollback protocol.

## 1.0.0 — 2026-11-11 · Baseline

- Ctrl+S saves to the current file. Save As switches to the chosen path; Save Copy exports without changing the active document or its unsaved state.
- Write and validate a temporary PDF before atomic replacement. Detect external source changes, release render-worker file handles, and preserve edits on failure; retain existing PDF encryption and permissions.
- Add a baseline installer with default location D:\Applications\PaperDesk and a fixed launcher. Minor updates install into separate version directories, with an atomic active-version pointer and verified rollback.
- Add explicit local ZIP updates and authenticated private GitHub release checks/downloads. Validate manifests and SHA-256 before activation; isolate GitHub credentials from AI keys and strip authorization on CDN redirects.
- Keep existing OCR runtime and Windows credentials independent of application updates. Major version upgrades use a new baseline installer.

## 0.4.1 — 2026-11-11

- Replace editable API URL and model fields with linked selection lists for OpenAI and DeepSeek only; automatically choose each provider's official endpoint and protocol.
- List the current OpenAI Terra/Sol/Astra/Luna models and DeepSeek Flash, V4 Flash compatibility alias and text-only V4 Pro, with matching usage estimates and reasoning settings.
- Remember each provider's selected model and in-memory key separately. Changing models clears reading context while preserving the same provider's key.
- Mark text-only models and prevent unsupported page-image requests while keeping selection translation available.

## 0.4.0 — 2026-11-11

- Keep existing thumbnail images, list items, selection and scroll position visible during content edits; replace each image only when the updated render arrives.
- Use square text highlights and flat-ended freehand strokes. Preserve native editable annotations and their appearance across comment changes, undo and save/reopen.
- Add OpenAI GPT-6.1 Terra Responses and switchable DeepSeek/OpenAI-compatible profiles with explicit local credential storage, a no-document connection test, HTTPS enforcement and redirect rejection.
- Retain bounded reading context and reuse unchanged page images; show reported input/output/cache usage, estimated per-provider cost, output limits and a session spending threshold. Unknown usage is not reported as zero.
- Focus AI on floating selection translation and whole-page explanation. Translation returns only basic/contextual meanings (80 characters each, 512 output tokens); page explanations are capped at 600 characters and 1024 output tokens. AI PDF editing is disabled.
- Add optional Xiaomi-OCR-0 adapters and an isolated offline CPU runtime installed on D:; review/export Markdown and LaTeX without inventing searchable-text coordinates. Windows OCR remains available.

## 0.3.4 — 2026-11-11

- Select existing text directly over the original PDF glyphs. Clicking, dragging, copying and annotating no longer replace mixed fonts with a plain-text layout.
- Position the caret and highlight annotations using original character geometry, including mixed bold/italic text, repeated words, rotated pages and separate table columns.
- Preserve UTF-16 ranges, non-BMP characters, combining marks and ligatures when selecting text and handing the selection to the editor.
- Start text editing on actual typing, paste or deletion, preserving the selected range and first input without an extra mode switch. Formula/rotated-text rewrite safeguards remain in place.
- Add original-glyph selection, pixel preservation, annotation-coordinate and font-layout regression tests.

## 0.3.3 — 2026-11-11

- Keep the current page visible when entering, finishing or canceling inline text editing; preserve zoom and scroll while background previews update.
- Keep the native caret, drag selection and typed draft available immediately, without drawing duplicate text over the original PDF while waiting for its background preview.
- Show the active tool with a checked ribbon button and current-tool label. Clicking an active tool again or pressing Esc returns to selection.
- Text boxes, pictures, highlighter strokes, text highlights and notes now complete one operation and return to selection; canceling insertion dialogs also exits the tool.
- Switching ribbon tabs cancels a pending drawing tool while preserving an existing text draft. Unchanged text clicks no longer rebuild the thumbnail list.
- Release the preview scene and cached callbacks explicitly when closing after inline editing.

## 0.3.2 — 2026-11-11

- Fixed a persistent UI freeze caused by automatic scrollbar visibility repeatedly resizing the fit-to-page viewport. Fit mode now uses stable scrollbar policies and fits the complete scene; manual zoom retains scrolling.
- Moved page and thumbnail rasterization into an isolated process so expensive PDF images do not block the interface.
- Load only visible thumbnails and adjacent pages, with a bounded cache and queue; the main preview takes priority.
- Cancel obsolete page renders when navigating, coalesce zoom/scroll requests, and reject stale document/page results.
- Reuse revision snapshots after edits rather than serializing the PDF on every viewport change; invalidate thumbnails after inline edits committed by navigation.
- Preserve original PDF rasterization, mathematical glyphs, high-DPI quality, and in-progress text selections/drafts.
- Added asynchronous rendering, process recovery, and preview integration regression tests.

## 0.3.1 — 2026-11-11

- Established a single version source, executable version metadata and repeatable release packaging.
- Portable ZIP files now contain a uniquely versioned top-level folder; different versions can be extracted side by side without replacing one another.
- Release packaging refuses existing version directories and verifies the built application's version.
- Added matching source archives, source-revision/per-file SHA-256 manifests, archive checksums, and upgrade/rollback instructions.
- No change to PDF editing behavior compared with 0.3.0.

## 0.3.0 — 2026-11-11

- Adaptive high-DPI PDF rendering, smooth resampling and high-resolution thumbnails.
- Visible-area rendering and refresh on zoom, resize and display DPI changes, while preserving editing drafts.
- Compact top area, reduced from 222 to 145 logical pixels.

## 0.2.0 — 2026-11-11

- Direct canvas text input, caret positioning, drag selection and movable/resizable text boxes.
- Freehand highlighter and selection toolbar for precise highlighting, copying and offline translation.
- Bundled 502 engineering glossary entries and preserved paragraph context for optional AI translation.

## 0.1.0 — 2026-11-11

- Initial Windows PDF workspace: thumbnails, page ordering/deletion/rotation, bookmark sections, merging and extraction.
- Text/image editing, annotations, local Windows OCR, and optional user-configured AI reading/edit proposals.
- Formula rendering preservation and safeguards for unreliable mathematical text extraction.
