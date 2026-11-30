# Teacher review guide — الأستاذ الذكي

This guide defines the minimum human-review standard before a knowledge item can be approved for retrieval evaluation or model adaptation. The queue is not a place to collect raw student conversations.

## 1. What a review item represents

Create one item for one independently answerable learning objective. It should contain:

- **Subject and track:** the exact Iraqi curriculum subject and branch (for this project, sixth scientific unless explicitly stated otherwise).
- **Question:** a clear student-style question. Keep necessary context in the question; do not rely on a student's chat history.
- **Proposed answer:** a complete, teachable answer in the language and notation expected by the curriculum.
- **Source title, edition, page:** the exact student textbook or permitted official source that was checked.
- **Evidence:** a short reviewer-only locator or excerpt sufficient to re-open and verify the source. Do not paste whole pages or chapters.
- **Reviewer and decision:** a real human reviewer must approve or reject the item with a brief reason.

## 2. Review checklist

Approve only when every applicable item is true:

1. **Curriculum match:** correct grade, scientific/literary track, subject, and edition. Never infer an edition from a filename alone.
2. **Source verification:** open the cited source and verify the page number and the claim. A catalogue listing can support catalogue metadata, not a textbook explanation.
3. **Correctness:** verify every factual statement, definition, formula, unit, sign, symbol, and final result.
4. **Reasoning:** for numerical or proof questions, independently redo the steps. Check substitutions, arithmetic, units, domain restrictions, and the final answer.
5. **Teaching quality:** explain why the method works, define symbols, and avoid skipping a step a sixth-grade student needs.
6. **Scope:** answer the asked question only. Do not add unverified chapter titles, page numbers, exam predictions, or unsupported claims.
7. **Citation honesty:** cite only the source actually used. If the answer relies on general scientific knowledge because the book passage is unavailable, label that clearly and do not invent a book citation.
8. **Privacy and rights:** remove names, Telegram/user/chat IDs, contact details, private messages, and unnecessary personal information. Do not copy large copyrighted passages into the item.

If any check fails or the source cannot be reopened, reject or return the item for correction. Never approve an answer merely because it sounds fluent.

## 3. Subject-specific checks

- **Mathematics:** independently solve the problem; check the method taught in the cited edition, notation, signs, units, and exact/approximate form.
- **Physics:** verify the governing law, assumptions, units, direction/sign conventions, substitutions, and dimensional consistency.
- **Chemistry:** verify formulae, balancing, oxidation states, conditions, units, significant figures, and reaction products.
- **Biology:** verify terminology, sequence, classifications, and distinctions that are easy to confuse.
- **Arabic / English / French:** verify grammar, spelling, translation nuance, text evidence, and the exact language of the curriculum.
- **Islamic education:** verify the exact wording and attribution against an authoritative permitted source; do not infer religious rulings.

## 4. When the correct answer is “not enough evidence”

Use an abstention case when the question asks for a page/chapter/topic not present in the verified source, mixes tracks or editions, contains an unreadable image, or cannot be answered confidently from permitted material. Record what evidence is missing. This teaches the system to ask a clarifying question or admit uncertainty instead of hallucinating.

## 5. Benchmark and training hygiene

- Keep paraphrases and near-duplicate questions together in the same data split.
- Keep the held-out test set inaccessible to training and prompt tuning.
- Do not use model-generated answers as ground truth without independent human verification.
- Do not export raw student conversations. Use manually authored or explicitly de-identified examples with consent and policy review.
- Keep source/edition/page and reviewer provenance with every approved item.
- Review a sample of the final exported JSONL before any training run; confirm split counts and inspect for private data.

## 6. Decision notes

A useful approval note says what was checked, e.g. “Re-solved independently; equation and result match the cited 2026 student edition, p. 84.”

A useful rejection note says what must be fixed, e.g. “Wrong edition; page 84 is from the 2024 book” or “Final answer is correct but the unit conversion is wrong.”
