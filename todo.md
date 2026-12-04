Here are 36, grouped by where they help. None are built yet.

## Running a book (QoL)

1. **Status command:** shows the stage, sections done out of total, figures drawn, and open issues without advancing the run.
2. **Auto-continue mode:** a headless loop that advances the run until it finishes or a tool fails, so you stop typing "Continue" hundreds of times.
3. **Adaptive units per turn:** the orchestrator raises or lowers the batch size from the context it has left, instead of a fixed three.
4. **Several books side by side:** each input gets its own `ssot-book/<slug>/` folder, so a second subject never collides with the first.
5. **Build command:** one command assembles the book from the manifest, replacing the manual `cat` step.
6. **Per-chapter output:** the build can produce one file per chapter as well as the full book, which keeps files small.
7. **Interrupted-unit detection:** a marker written at the start of each unit, so a half-written section is redone instead of trusted.
8. **Size estimate after planning:** the section count, figure count, and expected number of turns, reported before drafting starts.
9. **Optional settings on the input line:** region, exam version, language, depth, and figures on or off, all with defaults so one plain input still works.
10. **Checkpoint per section:** a git commit after each passed section, so a bad stretch can be rolled back.
11. **Run log:** one line per turn with the units done, retries, and fallbacks taken.
12. **Install self-test:** a tiny built-in sample subject that confirms the plugin, web search, and figure export all work before a long run.

## Reading the book (UX/UI)

13. **Table of contents:** generated from the manifest, with links.
14. **Glossary:** built from the Terms list the run already keeps.
15. **Back-of-book index:** each term with the sections that use it.
16. **Cross-reference links:** mentions of earlier sections become links that still resolve after concatenation.
17. **PDF and EPUB export:** a conversion step with the figures embedded.
18. **Single-file HTML reader:** sidebar navigation, search, and a dark mode.
19. **Formula typesetting:** a set notation for mathematics, so calculation sections render properly in every export.
20. **Figure accessibility:** a title and a long description inside each SVG for screen readers.
21. **PNG fallback for figures:** for converters and e-readers that handle SVG poorly.
22. **Quick-reference appendix:** the tables, formulas, and thresholds from reference sections collected at the back.
23. **Exam-objective map:** for certifications, an appendix listing each blueprint objective with the sections that cover it.
24. **Front matter page:** what the book covers, the exam version, the research date, and what a book cannot teach for this subject.

## Accuracy and trust

25. **Mechanical lint script:** a script that checks broken links, numbering, missing files, and banned phrases, which is cheaper and more dependable than asking a model.
26. **Second-model checker setting:** name a different model or provider for the checks, so the checker doesn't share the writer's blind spots.
27. **Plain-language quality report:** the scenario pass rate, coverage, dropped claims, and dropped figures, written for someone who isn't an expert in the subject.
28. **Source ranking:** official and primary sources outrank secondary ones, and high-stakes claims need a minimum rank.
29. **Your own sources folder:** PDFs or notes you drop in are read first and preferred over web results.
30. **Offline mode:** with no web search, the run works only from supplied sources and says so in the front matter.
31. **Refresh command:** months later, it re-checks the volatile claims and rewrites only the affected sections.
32. **Exam-version change detection:** on refresh, it compares the current blueprint to the one the book was built against and lists what moved.

## Writing and teaching quality

33. **Editable style list:** the banned writing patterns live in a file, so you can add mannerisms you notice.
34. **Preferred-term and notation registry:** one name, one symbol, and one unit system per concept, enforced across sections.
35. **Duplicate-teaching check:** uses the commitments list to find the same idea explained twice in different words.
36. **Full mock exam:** for certifications, a full-length exam weighted by the blueprint, with complete answers and reasoning.

I would start with 2, 25, 27, and 29. Auto-continue removes the most tedium, and the other three do the most for trusting a book in a field you can't check yourself.
