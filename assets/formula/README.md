# Offline equation resources

PaperDesk uses Ziamath 0.13 + Ziafont 0.11 + latex2mathml 3.81.1 to produce
self-contained SVG glyph paths, then MuPDF converts the same SVG to vector PDF.
The bundled STIX Two Math font is used for mathematical glyphs. The renderer
runs in a separate, cancellable process with bounded input, output and time.
No network, browser, TeX installation or JavaScript-to-Python bridge is needed.
The build hook in `source/build_hooks` collects QJSEngine's library dependencies
without unused QML designer and visual-control resources.

Microsoft equation input is accepted as presentation MathML from the clipboard
or UnicodeMath linear source. OMML/DOCX objects are not imported. MathML remains
a first-class source; it is not forced through a potentially lossy LaTeX roundtrip.
The editor provides source input, templates and a vector preview; it is not a
structured WYSIWYG equation field.

## Sources and reproducible JavaScript bundles

| Resource | Upstream | Version | License |
|---|---|---|---|
| `unicodemath.js` | https://github.com/MurrayIII/UnicodeMathML | npm unicodemathml 1.0.7 | MIT |
| `mathml-to-latex.js` | https://github.com/asnunes/mathml-to-latex | npm mathml-to-latex 1.8.0 | MIT |
| Embedded XML parser | https://github.com/xmldom/xmldom | 0.9.10, pinned by the upstream 1.8.0 package-lock | MIT |
| Ziamath | https://github.com/cdelker/ziamath | 0.13 | MIT |
| Ziafont | https://github.com/cdelker/ziafont | 0.11 | MIT |
| latex2mathml | https://github.com/roniemartinez/latex2mathml | 3.81.1 | MIT |
| STIX Two Math | https://github.com/stipub/stixfonts | 2.11 b159, distributed by Ziamath 0.13 | SIL OFL 1.1 |
| DejaVu Sans | https://github.com/dejavu-fonts/dejavu-fonts | 2.37, distributed by Ziafont 0.11 | Bitstream Vera / DejaVu terms |

The npm archives were verified against registry SHA-512 integrity values:

- unicodemathml 1.0.7: `sha512-jq2VfTEH3GFN4a2upgA4PD024AwBNFvB8gp3U43jDH0BEzy6if5LdQk4twlimV80x55CV8rPshQopp8wH+c7Vg==`
- mathml-to-latex 1.8.0: `sha512-gQ0uK3zqB8HwlfaXJkEL5rgaZNbKUiBMmBP/B/W+b+t6KcseLSuYb1b0BjLgS9ZiQa24ePkqTX8/6FaQuDL7wQ==`

The latter package's npm `gitHead` is
`8c103074e8d337aeb0ca1097c610a6f5502655c0`; its committed package-lock fixes
`@xmldom/xmldom` to 0.9.10. The source supplement preserves that commit's
source archive, npm archives and original notices, with SHA-256 recorded in
`licenses/THIRD_PARTY_SOURCES.json`.

Build the checked-in bundles with esbuild 0.28.2 (build tool only). Run these
commands from the directory containing the extracted packages. The relative
entry paths appear in the generated JavaScript.

```text
esbuild unicodemathml-1.0.7/package/unicodemathml.js --bundle --format=iife --global-name=UnicodeMathML --target=es2016 --outfile=unicodemath.js
esbuild mathml-to-latex/package/dist/bundle.min.js --target=es2016 --outfile=mathml-to-latex.js
```

ES2016 syntax is required by QJSEngine. Runtime shims supply `globalThis`,
`performance.now`, no-op console methods and one-level `Array.flat`; conversion
arguments are passed as QJSValue strings, never concatenated into executable code.
The Markdown integration in UnicodeMathML is not used or imported. Its parser
and converter are bundled locally. License texts are included in this directory.

MathLive + MathJax were also investigated. They support richer visual input, but
the current Qt Essentials runtime does not contain WebEngine. This release uses
the native editor and keeps rendering independent from the PDF object format.

References: https://mathlive.io/mathlive/guides/integration/ ;
https://docs.mathjax.org/en/latest/options/output/svg.html ;
https://learn.microsoft.com/en-us/office/math/mathml
