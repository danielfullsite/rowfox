# Launch video
The 26-second 1080x1920 silent demo is rendered from the actual synthetic CLI example. The source script uses Pillow, FFmpeg and the supplied local fonts (not runtime dependencies of Rowfox). The final MP4 is delivered separately. No private data or copyrighted music. For publication, make the repo public only after owner approval.

## English caption draft
The AI got the total right. It still lost an order.

Rowfox checks AI-generated exports against the original data, catches silent row-level changes, and replays a reviewed delivery contract. One CLI. A portable skill. No API keys.

Try the synthetic demo: github.com/danielfullsite/rowfox

#OpenSource #AI #AIAgents #DeveloperTools #DataQuality

## Optional voiceover
Your AI says the work is done. The total is correct. But it lost an order and changed another amount. Rowfox finds both with one command. Fix the file and run it again. Now the checks pass. Pin the original data, check the output, and replay the receipt. Give your AI agent unit tests for its work.

## 15-second challenge

From the repository root, with Rowfox, Node, sharp, FFmpeg, Inter and DM Mono
available, run `node release-media/challenge.cjs /tmp/Rowfox-15s.mp4`.
The silent vertical clip uses only the synthetic orders. The renderer checks
the expected FAIL and PASS with the real CLI before rendering.

Draft caption: Both exports total 200. One order disappeared. Can you spot it?
Run `python -m rowfox demo` from a checkout. What would your checks catch?

Borrador: Las dos versiones suman 200. Desapareció un pedido. ¿Lo ves?
Prueba el ejemplo local con `python -m rowfox demo` desde el repositorio.
