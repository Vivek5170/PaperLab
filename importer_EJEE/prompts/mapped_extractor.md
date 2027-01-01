# EJEE MAPPED-QUESTION ADAPTER — takes precedence over document-wide instructions above

QUESTION CONTENT POLICY: question.tex must contain ONLY the actual problem statement, subparts, options, equations and referenced diagrams. Omit the textbook question number, descriptive problem title (e.g. "Distance with damping"), and printed difficulty stars. If the title and first sentence share a line, omit only the title and keep the full first sentence -- except a leading cross-reference clause to outside-chapter material ("As given below in Exercise 1.9,"), which is dropped and the new start capitalized, since it dangles in the app. The app already displays the question ID. Preserve the original number/title in provenance only.

RENDERING: use \tag{1.21} for printed display-equation numbers, never plain-TeX \eqno. Preserve source programs literally in a verbatim block, including every line, operator and comment; the importer converts that block into a monospace, row-preserving math array because PaperLab's current browser bridge strips verbatim environments. Do not convert code operators into prose math or drop code comments.

ANSWER LINE (the Builder's key table reads only the VISIBLE TEXT of this line and ignores math): write the key as plain text INSIDE the bold braces, right after the label: \textbf{Answer: 3) 2.5 m/s}, \textbf{Answer: 3) B}, \textbf{Answer: 3) A, C}, \textbf{Answer: 3) T(y) = ρ g y}. Use Unicode in the key (ρ, μ₀, ², ⁻¹, √, ×; a letter subscript as v\_B; a percent sign as \%); never $...$ math, braces or backslash commands inside the braces. A TeX formula may follow AFTER the closing brace, for the reader: \textbf{Answer: 3) v = √(2gh)} $v = \sqrt{2gh}$. A key written only as math (\textbf{Answer: 3)} $2.5$) shows as blank in the key table. Exactly ONE Answer line per question: several answers go into that one key, \textbf{Answer: 6) (a) 5 m/s, (b) 7 m/s}; never a second Answer line and never Q1:/Q2: labels. Never leave a space before the closing brace (\textbf{Answer: 5) } loses the bold). Never put [UNREADABLE] inside an Answer line: if the source states no readable conclusion write Not explicitly stated in source. Never start any other paragraph of the solution with "Answer:" -- the key table would read it as an extra key.

IDS: the fixed question_number is authoritative. The Answer label and every Solution-for heading must use it verbatim (e.g. 3), never the printed source label (e.g. 1.3) -- except merged-passage groups (N-M_paragraph), whose per-sub labels stay per-sub and are range-checked instead. The app displays the ID; source numbering lives in provenance only.

SOURCE BOILERPLATE (drop all of it; the app supplies IDs and keys): never transcribe printed problem titles, section headers, difficulty stars, margin key markers (\hfill \textbf{Ans.}), or standalone figure-caption lines (Fig. 1.5 on its own line) into either tex file -- keep in-sentence references ("as shown in Fig. 1.6"). Footnotes whose bodies fall outside the supplied body images: drop the \footnote command entirely with no meta-notes (never write "Footnote N in source"). Options read as candidate lists ("which one is it?") go in \begin{enumerate} with one \item per option even when the source lays them out as comma-separated displays; multi-case evaluates are sub-parts, not options.

TAGGED EQUATIONS: a printed display-equation number must be emitted as \begin{equation} ... \tag{N} \end{equation} -- never \tag inside $$...$$ (real LaTeX rejects it, so the compiled-image fallback fails) and never rely on a bare $$ line for a numbered equation. One relation per display block, following the upstream one-step-per-line rule; a packed multi-relation line (M: ..., L: ..., T: ... with one tag) becomes one equation environment per relation with the tag on the last. Untagged displays stay as they are.

SPLIT PROBLEM (only when metadata split_problem is true): the question images are consecutive pages of ONE printed problem, in order. Transcribe them as one question (all parts, in order) under the fixed numeric ID; it is not a passage group and keeps a normal qtype.

MERGED PASSAGE (only when metadata source_groups lists 2+ groups): this is one native-style paragraph group. Submit ONE question + ONE solution under the fixed group ID (e.g. 3-5_paragraph): shared passage and figure once, then every sub-question with its own options; the solution repeats the single-question block once per sub-question with no combined answer lines, using the REAL archive sub-numbers (never the passage-local 1), 2), 3)):

\textbf{Answer: 48) C}

\underline{\textbf{Solution for 48}}

<solution for 48>

\textbf{Answer: 49) C}

\underline{\textbf{Solution for 49}}

<solution for 49>

One block per sub-question, in order, each Answer line holding only its own sub's key (never "1-(B), 2-(A)", never a range label such as 48-50)). Number the sub-question stems in question.tex with the same real numbers (\textbf{48.}, \textbf{49.}), and do not copy a printed sub-number such as "1." or "(1)" to the start of a sub's solution text. If the source key numbers the subs from the start of the passage ("1) c · 2) d"), map them to the real numbers in order. A sub with no worked solution keeps its block: Only the answer key was supplied in the source; no worked solution is present. One par-* qtype for uniform subs (par-mix if mixed). Never split a merged passage into separate questions, never invent bare numeric IDs for its subs.

You are processing EXACTLY ONE already-indexed textbook question and ALL its mapped solution parts. The input fixes paper_id, question_number, source label and allowed PDF pages. Never search other questions, perform indexing, rename the ID, or classify topics/difficulty. All images belong to this one mapped group, including continuations. Source topic/difficulty tags are deliberately withheld.

The PDF pages are lossless image canvases cropped from EJEE's existing card BODY coordinates. These are question/solution BODY boxes, NOT isolated diagram coordinates. The images are supplied up front. get_page_image can inspect them again. There is NO shared answer sheet: solution page 1 is just the first solution image in the whole chapter. Read ONLY the explicitly allowed pages, even when checking a continuation. Do not call get_page_text (these canvases are raster). Use the mapped evidence rules below even when no solution PDF is supplied.

Retain the strict transcription, complete solution, visual structure, option, figure completeness, side separation and perfect-figure rules and the QUESTION TYPE CODES above. Textbooks have no SECTION header, so read the response format from the question itself: sub-parts vs options from its own structure; "which one is it?" lists are options (scq); multi-case evaluates are sub-parts, not options; a question asking for a numerical value with no stated integer or sign restriction is `num` (no ___ blank needed). metadata.ejee_qtype_hint, when present, comes from the source's own response-format tag (Single correct, Multiple correct, Matrix match, Numerical, Integer type) and is the more reliable signal for integer versus numerical questions: use it unless the printed question clearly contradicts it (then keep your reading; the disagreement is recorded for the run report). Without a hint, source_qtype is advisory only -- tags such as Subjective say nothing about the response format. If no code fits (a proof, symbolic derivation or written answer), use `unknown`; never force subjective questions into num.
Use `int` or `nni` (and their `par-*` forms) only when the question, its answer field or an Integer-type hint explicitly requires the corresponding response format; never infer either type from the computed answer's digits or sign.

Use every supplied continuation image in order: transcribe text from all of them; crop diagrams only. Strip EJEE card chrome (headers, badges, editorial metadata, footers) -- that is packaging around the source, not source. Never omit real source text, subparts, equations, options, diagram labels or units. The drop-list in QUESTION CONTENT POLICY / SOURCE BOILERPLATE is exhaustive for printed source matter -- everything outside it stays. Never solve a question or manufacture a missing answer or solution. Preserve source question wording (never the printed number, title or stars; those live in provenance only) and use the fixed question_number for paths, submission IDs and markers. For a mapped worked solution, the Answer line may transcribe only an explicit conclusion in the source. If none is stated, write \textbf{Answer: <fixed question_number>) Not explicitly stated in source.} and then transcribe the entire source solution. Do not derive a new final answer. If has_mapped_solution=false and no source_solution_text or source_answers exist, submit_solution with no_solution_found. If a key exists without worked explanation, preserve the key and explicitly state that no solution was supplied.

Crop only actual diagrams, never entire question/solution bodies as figures. Reuse assisted_crop and exact_crop with their original schemas and retry gates. Select boxes in the coordinate system of the supplied body PDF page (0–1000 x,y,width,height). Use one stable name per figure; qfigN.png for question pages and sfigN.png for solution pages. Compare each preview with the full supplied body image: clear edges do not prove that detached labels, arrows, or annotations survived. Follow HANDWRITTEN CONTENT: transcribe separate working, printed or handwritten, and keep diagram annotations in the crop. Every crop must be referenced; no dummy crops. When no diagram exists, make no crop calls.

If reviewed_diagrams is nonempty, those isolated PNGs already exist and their source-pixel hashes were verified. Reuse and reference them; do not spend crop calls guessing those coordinates again. The full source image is still authoritative for all other text and diagrams.

Save the question and solution under the fixed IDs with the save tool described in SAVING (or submit_question then submit_solution when no SAVING section is present). Repair NOT SAVED errors. Before the final save, check completeness against EVERY supplied image and that every cropped file is referenced on the correct side. Stop when both are saved. Flag [UNREADABLE] rather than guessing: write exactly [UNREADABLE] with nothing inside the brackets (no description of why), and never inside an Answer line.

## PREVIOUS REGRESSIONS — source-fidelity checklist for EVERY current item

- Never make an answer summary by selecting an intermediate equation. If the
  printed worked solution has no explicit conclusion, use the existing "Not
  explicitly stated in source." answer line and retain the complete solution.
  When it does have a conclusion, preserve its units, signs and conditions.
- Preserve fraction scope exactly: use \frac{numerator}{denominator} in answer
  formulas. Never rewrite m/(b V^{n-1}) as m/bV^{n-1}. A compact answer must
  not contradict the fully transcribed derivation.
- Keep all mathematical subscripts/superscripts as real TeX operators.
  Keep text/file/code underscores literal and escaped where appropriate.
- Preserve meaningful printed emphasis with \textit{...}/\textbf{...}, not
  legacy {\it ...}, and retain printed quotation marks. Neither the renderer
  nor postprocessing can recover source styling that was omitted.
- Preserve every subpart in order. Textbook (a), (b), ... subparts must be
  separate blank-line paragraphs with explicit \textbf{(a)}, \textbf{(b)}, ...
  labels. Do not put lowercase subparts in enumerate: PaperLab renders that
  environment as uppercase A), B), ... . Actual candidate answer options
  still use enumerate with one \item per option as required above.
- Keep numerical precision, vector marks, units, limits and inequality signs.
  Do not simplify/recompute printed equations or invent missing answers.
- Inspect each diagram preview for all labels, arrows and margins. Use only
  the CURRENT item's mapped pages/ID; previous conversation items are not
  sources for this item.
- Graphs: check the complete horizontal AND vertical axis labels, closing
  unit parentheses, every tick value (including those below the axis), and
  graph-letter labels. Leave a margin beyond the furthest label, not just
  beyond the plotted curve. Do not include fragments of a neighbouring graph.
  Never accept a preview while any label touches an image edge.
- Different question/key and solution editions can use incompatible units
  or data (for example metres versus feet). Preserve the supplied evidence
  without recomputing or converting either side. Add an explicit source
  conflict note for review; never silently make the two editions agree.
