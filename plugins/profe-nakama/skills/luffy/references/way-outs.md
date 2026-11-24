Block: Way out of every control — one per control that can refuse a document, read by the owner of the document on the third attempt (workflow «Delivery gate»).

# Way out of every control

Every control that can refuse a document has its way out here: what to change so the document passes the whole delivery gate, without creating another failure (creator, 2026-11-03): «OJO, MUCHO OJO Y CUIDADO con dejar un control sin salida o salida ambigua o salida errada que genera otro problema y después todo colapse de nuevo». the test named in each row applies its way out and checks that the result passes; a control without its row here and its test fails the plugin's tests, so it cannot be published.

Kinds: **content** — the owner changes the document; **input** — luffy or the owner gives the missing data; **generator** — the generator does it by itself, the owner only rebuilds; **invariant** — a plugin defect that a correct call never triggers: apply the way out, rebuild, and deliver the draft with `deliver.py … --last-attempt`, which reports what still fails (workflow «Delivery gate», attempt 3).

A generator that crashes before the gate is not a control and has no row here: its way out is in workflow «Tools that fail» (rewrite the failing part of the spec in another form the program accepts, rebuild, deliver, and send a notice).

| id | control | documents | kind | way out | test |
| --- | --- | --- | --- | --- | --- |
| slogan | title shaped as a slogan | all | content | Rewrite the title as a plain description of what the slide or section teaches: «¿Qué es Internet?», «Tipos de mercado». | `test_slogan_titles_are_rejected` |
| casename | case name | Word cases, deck «Ejemplo:» | content | Name the case as a person would: the trade or place alone («La soda», «El hostal»), without wordplay, «de don/doña», «de los» or adjectives. | `test_plain_human_names_pass` |
| fignum | figure numbers repeat or skip | Word | content | Renumber every «Figura N» in order of appearance, 1, 2, 3…, after moving or removing one. | `test_figure_numbers_have_no_gaps_or_repeats` |
| glossary | «Glosario» section | Word | content | Remove the section; explain each term where it is taught. `finish_anthology.py` removes it from the Antología. | `test_no_glossary_anywhere` |
| examcase | case part outside 2 to 5 points | exam | content | Give the case part 2 to 5 points: split a bigger case into two cases, or move the extra points to another part. | `test_a_case_part_worth_more_than_five_points_is_flagged` |
| rubric | rubric levels and wording | practice, project, exam | content | Use only «Logrado (3 pts)», «En proceso (2 pts)», «No logrado (0 pts)»; Logrado says «correctamente» and all of it; No logrado «ningún … o todos son erróneos»; En proceso «de 1 a n-1»; never repeat a number. | `test_a_good_rubric_passes` |
| total | points table without «Total» | Word | generator | Build points tables with the shared generators (`rubric_table`, the exam's parts table), which end with «Total»; a hand-made points table gets a last «Total» row. | `test_total_way_out` |
| colcentre | short-data column not centred | Word | generator | Every generator calls `table_style.center_all`; rebuild. | `test_single_data_columns_are_centred` |
| valign | cell not vertically centred | Word | generator | Every generator calls `table_style.center_all`; rebuild. | `test_every_cell_centred_passes` |
| geo | place name | all | content | Replace the place with a neutral description of the case: «una casa de dos plantas», never «… en Cartago». | `test_geo_way_out` |
| pct | percent with a space | all | content | Write «94%», without the space. | `test_percent_with_a_space_is_rejected` |
| md | visible Markdown marks | all | content | Remove the marks: bold and italic are real formatting (`**…**` only in specs the generators read), commands go in the code component. | `test_md_way_out` |
| foreign | language marks other than Spanish | all | generator | Every generator calls `language.spanish` after saving; rebuild. | `test_foreign_way_out` |
| replace | words to replace («póster») | all | content | Use the Spanish word the rule gives («cartel»). | `test_poster_becomes_cartel_keeping_case_and_number` |
| exists | destination already exists | all | input | Deliver with `--replace` (it backs up the delivered file first). | `test_replace_backs_up_the_delivered_document_first` |
| nofonts | deck without `--fonts` | deck | input | Pass `--fonts <topic's hidden folder>/fonts` (and `--images`, `--out-of-scope`). | `test_nofonts_way_out` |
| blank | blank page before a page break | Word | content | Remove the empty paragraphs before the break; spacing comes from real paragraphs. | `test_blank_way_out` |
| breakgap | gap left by a page break | Word | content | Remove the forced break and leave the air before the next block (space before), so the next block starts where it fits. | `test_breakgap_way_out` |
| emptytop | page starts with an empty line | Word | content | Remove the empty paragraph; give the next paragraph its space before. | `test_emptytop_way_out` |
| toobig | block taller than a page | Word | content | Split the block into two blocks with their own lead-in, or present it another way (a shorter table, a list); never cut a table or a case. | `test_toobig_way_out` |
| risk | block ends within 8 pt of the page end | Word | content | Move it away from the edge: one line more or less before it (practices, projects and exams: the build fits the air by itself). | `test_risk_way_out` |
| jumpgap | block jumps a page leaving a gap | Word | content | Antología: add real text of the theme before the block so it moves whole to the next page, or shorten the block so it fits. Practice: the build fits the air; then cut loose rows, else ask another way (brook practice.md «Page layout»). Project and exam: shorten the block or move a part that does not depend on it. | `test_jumpgap_way_out` |
| lonestart | short start of a paragraph alone at the page foot | Word | content | Keep the short start with its continuation: set «keep with next» and «keep lines together» on it, so both move to the next page (`finish_anthology.py` does it in the Antología when that opens no gap). If moving it leaves a gap, apply «jumpgap». | `test_lonestart_way_out` |
| glued | object glued to the text | Word | generator | The generators leave TABLE_AIR (12 pt); rebuild; in the Antología, `word_spacing.py` adds it. | `test_glued_way_out` |
| glued2 | two components glued | Word | generator | `word_spacing.py` adds a spacer between components; rebuild. | `test_glued2_way_out` |
| ambig | vague rubric criterion | practice, project, exam | content | Replace the vague word («mayoría», «algunos», «bien») with a checkable count or fact: «los 3 datos», «de 1 a 2 datos». | `test_ambig_way_out` |
| fixedcol | rubric without fixed columns | practice, project | generator | Build the rubric with the shared `rubric_table`; rebuild. | `test_fixedcol_way_out` |
| cutword | word cut in a cell | Word | content | Practices: the build fits the columns by itself. Other tables: shorten the heading or the cell to words that fit, or give the column more width. | `test_cutword_way_out` |
| stmtsplit | statement may split across pages | Word | generator | The generators keep together every paragraph kept with the next; rebuild. A document from an older version: set «keep lines together» on those paragraphs. | `test_a_statement_that_keeps_with_the_next_but_can_split_inside_fails` |
| wide | table wider than the text | Word | generator | Build tables with the components (`Kit.table`), which take the text width; rebuild. | `test_wide_way_out` |
| rows | table rows do not keep together | Word | generator | The generators keep every row with the next; rebuild. | `test_a_table_whose_rows_do_not_keep_together_fails` |
| fill | practice page with too little content | practice | content | Remove the exercise alone on that page (brook practice.md «Page layout»), or move a part that does not depend on others. | `test_lone_way_out` |
| onepage | rubric or distribution over one page | practice, project, exam | content | `rubric_table` shrinks to 11 pt by itself; if it still does not fit, grade related items together (`rubrica_grupos`) so the rubric has fewer rows. | `test_rubricfit_way_out` |
| fit | text does not fit its box | deck | content | Shorten the text, or enlarge the box keeping the margins; never a smaller font than the content size. | `test_fit_way_out` |
| minsize | text under the minimum size | deck | content | Use the content size (20 to 22 pt) or the title size; shorten the text instead of shrinking it. | `test_minsize_way_out` |
| overlap | shapes overlap or leave the slide | deck | content | Move or resize the shapes so nothing crosses anything else and everything stays inside the slide; decoration is named «~…». | `test_overlap_way_out` |
| centring | content not centred in its container | deck | content | Place the text with the engine's `center_ink` or `numbered_disc`, never by eye. | `test_centring_way_out` |
| pills | label outside the screen border | deck | content | Keep the label inside its container's inner border with the same clearance on every side. | `test_pills_way_out` |
| scope | term outside the unit | deck | content | Remove the term and rebuild the slide around the theme's own essential points. | `test_scope_way_out` |
| photobal | photos of one category in a row | deck | content | Swap one photo for another category from the index, or move it to another slide. | `test_two_photos_in_a_row_of_the_same_category_pass` |
| withprev | element entering «with previous» | deck | content | Give the element its own click or its own «after previous» step with the engine (`sl.click`, `sl.then`). | `test_withprev_way_out` |
| zip | package not as Office writes it | deck | generator | Build with the engine, which writes the package as Office does; rebuild. | `test_zip_way_out` |
| empty | content slide with a large empty area | deck | content | Add more of the theme's content from the Antología, or take a layout with a resource that carries it (an image beside the text, cards, a table). | `test_a_full_slide_and_a_slide_without_content_resources_pass` |
| cover | cover with extra data | deck | content | Keep only the unit and the teacher's name. | `test_cover_holds_only_unit_and_teacher` |
| thanks | closing slide with extra data | deck | content | Keep only «Muchas gracias» and the teacher's name. | `test_thanks_slide_holds_only_the_thanks_and_the_teacher` |
| tablerows | table rows of different height | deck | content | Shorten the text that wraps to two lines, or give all rows the height of the tallest. | `test_body_rows_have_equal_height` |
| dots | lone decorative dot | deck | content | Put the dot on every sibling or on none. | `test_a_lone_decorative_dot_in_a_table_is_reported` |
| imgcard | image and card of different heights | deck | content | Give the image and the card the same height and top. | `test_an_image_and_a_single_card_side_by_side_share_height` |
| resolution | low-resolution image | deck | content | Take a photo of 1920 px or more from the bank. | `test_low_resolution_images_are_reported` |
| sharpness | blurry or enlarged photo | deck | content | Take another, sharp photo of 1920 px or more. | `test_a_sharp_photo_passes` |
| flow | animation out of reading order | deck | content | List the steps in reading order: title, then text, then the rest. | `test_animation_in_flow_order_passes` |
| block | several elements entering at once | deck | content | Give each element its own step. | `test_a_card_animated_as_one_passes` |
| intro | intro without its content | deck | content | Put the intro in the same step as the element it introduces. | `test_an_intro_followed_by_its_content_passes` |
| unanim | element not animated | deck | generator | `finalize` animates every shape; rebuild with the engine. | `test_every_shape_animated_passes` |
| connector | connector apart from its element | deck | content | Put each connector in the same step as the element it leads to. | `test_a_connector_with_its_element_passes` |
| chain | «after previous» chain without a pause | deck | generator | Build the chain with the engine (`sl.then`), which leaves the delay; rebuild. | `test_a_chain_without_a_pause_is_reported_and_the_engine_chain_passes` |
| siblings | siblings in one step | deck | content | Give each sibling its own step, in reading order. | `test_one_click_per_sibling_passes` |
| note | note in the wrong step | deck | content | Place the note right after the text it complements, or at the end. | `test_a_note_at_the_end_passes` |
| cycle | cycle arrows by hand | deck | content | Draw the arrows with the engine's `cycle_arrows`. | `test_engine_cycle_arrows_pass_and_sit_behind_the_boxes` |
| chips | chips back too soon, misaligned or orphaned | deck | content | Use chips again only after the slides the rule asks; spread the row over the full width; balance two rows (never one orphan chip). | `test_a_chip_row_across_the_full_width_passes` |
| listed | more than three items in a paragraph | deck | content | Give the items another form (chips, cards, a list of steps) or keep three. | `test_three_items_in_a_paragraph_pass` |
| highlight | highlight outside the palette | deck | content | Use a palette colour (`highlight=<palette colour>`). | `test_a_highlight_from_the_palette_passes` |
| rotation | same resource on consecutive slides | deck | content | Change one of the two slides to another resource or card design. | `test_different_resources_on_consecutive_slides_pass` |
| variety | outcome without an image or an inverted background | deck | content | Give that outcome a slide with an image and one with the inverted background (declare `"fondo": "invertido"`). | `test_each_outcome_with_an_image_and_an_inverted_background_passes` |
| words80 | more than 80 words | deck | content | Synthesise the text, or carry part of it in a component; split the slide only when it is really needed. | `test_80_words_pass` |
| besidetable | text beside a table | deck | content | Put the text in another slide, or shorten the table to one row. | `test_a_one_row_table_or_less_text_passes` |
| contentsize | content text of another size | deck | content | Write all content text at one size, 20 to 22 pt. | `test_content_in_one_size_from_20_passes` |
| icons | icons from another set | deck | content | Take the icon from the deck's set. | `test_a_deck_mixing_icon_sets_is_reported` |
| emphasis | emphasis larger than the title | deck | content | Emphasise with a shape or a colour, at most 80% of the title's size. | `test_no_sentence_is_larger_than_the_title` |
| typescale | size outside the type scale | deck | content | Use one of the design's fixed sizes. | `test_a_clear_scale_passes` |
| cardnums | card numbers at different heights | deck | content | Start sibling titles at the same height (`common`). | `test_card_numbers_at_the_same_height_pass` |
| closing | same closing bar on many slides | deck | content | Vary the closing: a note, a phrase in italics, or none. | `test_the_same_closing_bar_on_many_slides_is_reported` |
| counts | theme with fewer than 2 content slides, outcome outside its row, or deck past 100 | deck | content | Give that theme at least 2 content slides, taken from the theme of its outcome with the most; an outcome outside its row (nami content-and-approval, the table by number of themes) goes only with the count the teacher approved (N7, recorded in the tracker), never beyond the row's «up to»; a deck past 100 content slides goes only with the reason recorded in the tracker, never past 110: otherwise condense the outcomes not approved yet. | `test_per_theme_and_per_outcome_ranges` |
| numcentre | number not centred | deck | content | Draw numbers with `numbered_disc` (or the section's measured offset). | `test_a_centred_number_passes` |
| marker | bullet below its first line | deck | content | Align the bullet with `align_marker(marker, text box)`. | `test_a_bullet_below_its_first_line_is_reported_and_its_offset_fixes_it` |
| arrowtext | arrow over a text | deck | content | Move the arrow or the text so the arrow stays clear of every text. | `test_an_arrow_clear_of_the_text_passes` |
| subtitle | subtitle without air | deck | content | Leave the design's air between the title and the subtitle. | `test_a_subtitle_with_air_passes` |
| italic | italic paragraph of more than one line | deck | content | Shorten the italic text to one line, or write it in roman. | `test_the_same_paragraph_without_italics_passes` |
| tabletext | table full of text | deck | content | Shorten the cells, or use another component instead of the table. | `test_a_short_table_passes` |
| draw | asks to draw | practice, project, exam | content | Ask to label a given diagram («Rotule…»), to choose or to write instead. | `test_labelling_a_given_diagram_is_allowed` |
| caselines | case shorter than 4 lines | practice | content | Give the case the data needed to answer, at least 4 lines. | `test_a_case_of_four_lines_passes` |
| sametable | same table in two items | practice | content | Join them in one table and grade by parts with `rubrica_grupos`. | `test_sametable_way_out` |
| escribe | column to complete without «escribe» | practice | content | Declare what goes in it: `"escribe": {"<heading>": "letra" \| "palabra" \| "frase" \| "frases"}`. | `test_a_column_to_complete_says_what_the_student_writes` |
| asocie | «Asocie» as a table or over 5 pairs | practice, exam | content | Write it in `correspondencia` with at most 5 pairs. | `test_a_matching_item_goes_in_correspondencia_with_at_most_5_pairs` |
| rows15 | table over 15 rows | practice | content | Keep at most 15 rows: cut loose examples; a set that only works complete is asked another way. | `test_a_table_of_more_than_15_rows_is_refused` |
| inline | numbering inline in one paragraph | practice, exam, questionnaire | content | Write the answer as a list (one item per entry). | `test_a_list_or_a_plain_answer_passes` |
| label | lines under a list without a label | practice | content | Add `"rotulo_lineas"` with what goes on the lines. | `test_lines_under_a_list_need_a_label_saying_what_to_write` |
| minlines | written question with under 2 lines | practice | content | Give it 2 lines or more, or declare `"construir"`, or `"sin_escritura": true` for an activity done in class. | `test_a_declared_space_to_build_passes` |
| groups | distribution missing, sums or cases do not match | practice | input | Ask the teacher both numbers (brook practice.md «Groups») and give one case per group. | `test_a_coherent_group_practice_passes` |
| grpnum | group cases not numbered from 1 | practice | content | Number the group cases 1, 2, 3… | `test_a_coherent_group_practice_passes` |
| grpans | group case without its answers | practice | content | Give each group case the answer of every item. | `test_a_coherent_group_practice_passes` |
| stated | directions say numbers of groups | practice, project | content | Write «Trabajen en los grupos que indique la persona docente». | `test_directions_never_say_how_many_groups_or_members` |
| key | missing «colegio» or «docente» | practice, project | input | Take them from the teacher's profile (`~/.profe-nakama/preferences/profile.json`). | `test_key_way_out` |
| rubricfit | rubric does not fit even at 11 pt | practice, project | content | Grade related items together (`rubrica_grupos`) so the rubric has fewer rows. | `test_rubricfit_way_out` |
| cells | sorting table with fewer cells than entries | practice | content | Add rows so every listed item has its cell (as many rows as the largest column needs), or split the list into two items. | `test_cells_way_out` |
| lone | exercise alone on the last page | practice | content | Remove it, with its answer and its rubric row (and its part when it is its only exercise). | `test_lone_way_out` |
| rowsfit | table does not fit where it starts | practice | content | Cut it to the rows the build says fit, adjusting answer and rubric; a set that only works complete is asked another way. | `test_rowsfit_way_out` |
| crosswordfit | crossword that fits neither where it starts nor on the next page with any of its layouts | practice | content | Keep the crossword's first words, as many as the build says fit (never under 5), in that order, adjusting answer and rubric; a set that only works complete is asked another way. | `test_crosswordfit_way_out` |
| nofit | practice does not fit without gaps | practice | content | Cut loose rows or items; if that is not enough, or they are a set, ask another way that fits. | `test_nofit_way_out` |
| pintro | project part without its introduction | project | content | Give the part its `"intro"`. | `test_pintro_way_out` |
| pgroups | project distribution, sums, group outside it, same topic | project | input | Ask the teacher both numbers; one topic per group. | `test_the_first_group_of_a_coherent_distribution_passes` |
| narrow | project case narrows the context | project | content | Remove the neighbourhood, age or audience from the case. | `test_narrow_way_out` |
| extotal | exam total differs from the spec | exam | content | Set `total` to the sum of the parts' points. | `test_extotal_way_out` |
| exadmin | exam administrative line does not fit | exam | content | Write the level as the programme names it («Undécimo»); the specialty, the subarea and the teacher's name may take two lines. | `test_exadmin_way_out` |
| exopts | options do not fit on one line | exam | content | Shorten the options. | `test_exopts_way_out` |
| extipo | part type the exam program does not build | exam | content | Write the part with one of the types the message lists (zoro exam.md gives each one's fields). | `test_extipo_way_out` |
| shortcase | short or restricted answer with a case, a rubric or another field | exam | content | Remove every field the message names and any case or rubric wording: the part keeps only `tipo`, `instrumento`, `ra`, `instruccion` and `items`; a question keeps only `pregunta`, `respuesta`, `ra`, `lineas`, `completar` (restricted: also `puntos` and `criterios`, its rubric). | `test_shortcase_way_out` |
| shortfields | short or restricted question without its data | exam | content | Write each question as {"pregunta": …, "respuesta": …} with both filled, and give the part at least one question in `items`. | `test_shortfields_way_out` |
| shortlong | short or restricted question over one sentence, too long, or with a situation told before what it asks (even joined with commas) | exam | content | Rewrite it as one direct question (30 words at most for a short answer, 45 for a restricted one), with no situation told before it. | `test_shortlong_way_out` |
| excorr | more than two correspondences or over 5 concepts | exam | content | Keep at most two correspondences (one is best), each with 5 concepts or fewer; remove the others or their extra pairs. | `test_excorr_way_out` |
| excorrtema | correspondence without one topic | exam | content | Write in `tema` the theme title as the Antología has it, list the approved Antología in `material_aprobado`, and use only concepts of that theme; with two topics, split it into two correspondences, one per topic. | `test_excorrtema_way_out` |
| excases | more than one case part | exam | content | Keep one case part and turn the rest into a short-answer part (`respuesta_corta`); when the content is very practical, make a performance exam instead. | `test_excases_way_out` |
| exseen | exam picture or figure not taken from the deck or a practice, or no longer there | exam | content | Name in `fuente` a picture the approved deck marks as content ({`archivo`, `diapositiva`, `imagen`}), a figure made with shapes in a slide ({`archivo`, `diapositiva`, `figura`: true or the group number}) or a practice's figure to label ({`archivo`, `punto`}) that is there today, with that file in `material_aprobado` and no `imagen` of the exam's own; or remove the part and give its points to another part. | `test_exseen_way_out` |
| exmarks | exam picture markers missing, of a wrong number or outside the picture; markers or answers given for a practice's figure | exam | content | Give `marcas` [[x, y]…], one per answer in the same order, each x and y from 0.03 to 0.97 from the top left of the picture; for a practice's figure give neither: its numbers and answers come from the practice. | `test_exmarks_way_out` |
| exfigure | figure made with shapes that cannot be redrawn faithfully (curved connector, freeform, SmartArt, table, chart, picture inside, rotated group or text, unknown shape) or whose texts do not fit their boxes at a legible size | exam | content | Choose another figure of the approved deck, or a group of this one without what was refused, or a picture marked as content; or remove the part and give its points to another part. | `test_exfigure_way_out` |
| exletters | figure letters missing, naming a text the figure does not have, repeated, an arrow without its answer, a box too small for its letter, or `marcas`/`respuestas` given for a figure | exam | content | Give `letras` [{`elemento`: the text of a box as it is in the figure, `forma`: `caja` or `flecha`, `respuesta`}], one box per letter (`vez` when the text repeats), an arrow for a box too small. | `test_exletters_way_out` |
| figpuzzle | item with a figure and a puzzle | practice | content | Keep one of the two in that item and move the other to an item of its own. | `test_figpuzzle_way_out` |
| shortpoints | short or restricted answer points | exam | content | Short answer: at most 5 expected answers, 1 point each (no `puntos` field). Restricted answer: give `puntos` a whole number from the number of expected answers up to 5. | `test_shortpoints_way_out` |
| shortend | completion sentence badly formed | exam | content | End the incomplete sentence on the word before the blank, never on an article, «ser»/«estar» or a preposition; one answer per completion, else ask it as a question without `completar`. | `test_shortend_way_out` |
| shortcount | statement does not say how many answers | exam | content | Write the number of expected answers in the statement («Cite dos…», «Explique 3…»). | `test_shortcount_way_out` |
| restrverbs | restricted answer mixes verbs or asks an opinion | exam | content | Keep only the higher-order verb («Explique…», «Justifique…») and ask about what was studied, never an opinion. | `test_restrverbs_way_out` |
| restrcriteria | restricted answer without its rubric | exam | content | Add `criterios` [[criterio, puntos]…], each with its text and whole positive points, adding up to the question's `puntos`; they print with the question as its rubric. | `test_restrcriteria_way_out` |
| puzzle | crossword or word search that cannot be built | practice | content | Do what the message says: one word of letters per entry (3 to 15), no repeats, a clue for each crossword word that does not contain the word; change words that cannot cross or that read inside another; fewer or shorter words until the word search has 112 letters or fewer. | `test_puzzle_way_out` |
| puzzlemake | asks the student to make a crossword or word search | practice | content | Give the puzzle in `crucigrama` or `sopa_letras` and ask the student to solve it. | `test_puzzlemake_way_out` |
| puzzlemissing | names a puzzle the item does not bring | practice | content | Put its words in `crucigrama` or `sopa_letras` on that item. | `test_puzzlemissing_way_out` |
| puzzlecount | crossword or word search with fewer than 5 or more than 10 words | practice | content | Add words of the topic up to 5, or remove words down to 10. | `test_puzzlecount_way_out` |
| figure | practice figure that cannot be built | practice | content | Do what the message says: at least one blank and one printed text, no repeated texts, each text shortened to the length the message gives, the number of elements it allows, one level of branches, a timeline in order, a decision as a question with its `no` and a step after it, each picture part with its `x` and `y`, only the fields it lists. | `test_figure_way_out` |
| figuremissing | names a figure the item does not bring | practice | content | Give the figure in its field (`mapa_conceptual`, `linea_tiempo`, `diagrama_flujo`, `espina_pescado`, `arbol_problemas`, `cuadro_sinoptico`, `diagrama_rotular`) on that item. | `test_figuremissing_way_out` |
| qschool | questionnaire without `--school` | questionnaire | input | Pass `--school` from the teacher's profile. | `test_qschool_way_out` |
| qcase | not review questions | questionnaire | content | Write short, direct questions with brief answers: no cases, names, amounts or double questions. | `test_a_short_direct_question_passes` |
| qempty | theme without questions | questionnaire | content | Give the theme its ten questions. | `test_qempty_way_out` |
| qspace | questionnaire not clean with 18 to 24 pt | questionnaire | invariant | The generator leaves the try with the fewest page problems as the draft: deliver it with `deliver.py … --last-attempt`. | `test_qspace_way_out` |
| sblock | unknown summary block | summary | content | Write the block with a catalogue component the summary knows (`p`, `h2`, `table`, `grid`, `cards`, `callout`, `definition`, `versus`, `steps`). | `test_sblock_way_out` |
| scomp | summary component that breaks a catalogue rule | summary | content | `grid` with an even number of cards, `cards` in multiples of 3, a `table` whose longest words fit the text width (shorter words or fewer columns). | `test_scomp_way_out` |
| spages | summary outcome over its pages | summary | content | Summarise further. | `test_spages_way_out` |
| sshort | summary outcome under its pages | summary | content | Add more of the Antología's content (never filler). | `test_sshort_way_out` |
| atheme | Antología theme without outcome | Antología | content | Give the theme its learning outcome in the spec. | `test_atheme_way_out` |
| acomp | Antología component that does not parse | Antología | content | Write the component as the catalogue shows it (luffy components.md). | `test_acomp_way_out` |
| afig | Antología figure that touches its canvas border | Antología | content | Shorten the figure's labels to a word or two, or give it fewer elements; the longer explanation goes in the text beside it. | `test_afig_way_out` |
| akey | Antología spec without «key» | Antología | input | Give the spec its «key». | `test_akey_way_out` |
| aexists | Antología already exists | Antología | input | Deliver with `--replace`. | `test_replace_backs_up_the_delivered_document_first` |
| tcat | plan value outside the catalogue | plan | content | Use a value from `assets/plan-catalogs.json`. | `test_tcat_way_out` |
| tfont | plan without Century Gothic | plan | generator | `teaching_plan_docx.py` uses Century Gothic, else Verdana, else Arial, by itself, and sends a notice (workflow «Tools that fail»); rebuild. Never install a font by hand. | `test_tfont_way_out` |
| t5 | plan cell over 5 lines | plan | content | Shorten the cell to 5 lines. | `test_t5_way_out` |
| efield | unknown design field | deck | content | Use the engine's design fields (engine.md). | `test_runs_take_the_design_defaults` |
| einvf | inverted design without «background» | deck | content | Give `inverted` at least `background` and the text colours. | `test_an_inverted_slide_takes_the_inverted_background_and_text_colours` |
| ebg | unknown background | deck | content | Use one of the engine's backgrounds (engine.md). | `test_background_uses_the_design` |
| ecycle | cycle boxes too close | deck | content | Spread the boxes so the arrows fit between them. | `test_engine_cycle_arrows_pass_and_sit_behind_the_boxes` |
| etimeline | timeline events missing, too many or too long for the slide | deck | content | Give at least 2 events with `fecha` and `etiqueta`; use as many events as the message says fit, shorten the labels, or place it higher. | `test_etimeline_way_out` |
| ehl | highlight outside the palette | deck | content | Use a palette colour. | `test_a_highlight_from_the_palette_passes` |
| emark | marker without text to align | deck | content | Give `align_marker` the text box the marker belongs to. | `test_a_marker_sits_on_the_first_line_capitals` |
| einv | inverted slide without «inverted» in the design | deck | content | Declare `inverted` in the design (`use_design(inverted=…)`). | `test_an_inverted_slide_takes_the_inverted_background_and_text_colours` |
| eanim | shape animated twice or not top-level | deck | content | List each top-level shape once in `sl.click`/`sl.then`; a shape inside a group is animated through its group. | `test_eanim_way_out` |
| esteps | slide builder and plan disagree | deck | content | Write a builder for every slide of the plan, and list in it as many steps as the slide's `builds` (or `clics`), so its clicks are `clics` minus `auto`. | `test_esteps_way_out` |
| erec | content slide without «recursos», «ra» or card design | deck | content | Declare `"ra"` and `"recursos"`, naming card and chip designs (`tarjetas:<design>`). | `test_declared_resources_are_recorded_for_the_checks` |
| etitle | title too long | deck | content | Shorten the title to two lines at the title size. | `test_etitle_way_out` |
| eauto | automatic steps not first | deck | content | List the automatic steps first. | `test_every_element_enters_on_its_own` |
| dexists | deck already exists | deck | input | Change the delivered deck in place, keeping the teacher's edits (nami SKILL.md, delivered decks), never rebuild over it; build a new one only with `replace=True`. | `test_dexists_way_out` |
| efill | unknown fill | deck | content | Give the shape a fill the engine knows: a colour, `("s", colour, alpha)`, `("l", angle, stops)` or `("r", stops)`. | `test_efill_way_out` |
