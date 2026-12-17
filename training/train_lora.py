"""Optional GPU-only LoRA/QLoRA supervised fine-tuning runner."""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path


def load_records(path, split):
    if not isinstance(split, str) or split not in {"train", "validation", "test"}:
        raise ValueError("split must be train, validation, or test")
    records = []
    with Path(path).open(encoding="utf-8") as stream:
        for line_no, line in enumerate(stream, 1):
            if not line.strip():
                continue
            try:
                row = json.loads(line)
            except json.JSONDecodeError as exc:
                raise ValueError(f"invalid JSON at line {line_no}: {exc.msg}") from exc
            if not isinstance(row, dict):
                raise ValueError(f"dataset line {line_no} must be a JSON object")
            row_split = row.get("split")
            if not isinstance(row_split, str) or row_split not in {"train", "validation", "test"}:
                raise ValueError(f"invalid split at line {line_no}")
            if row_split == split:
                text = row.get("text")
                if not isinstance(text, str) or len(text.strip()) < 20:
                    raise ValueError(f"invalid training text at line {line_no}")
                records.append(text)
    if not records:
        raise ValueError(f"no records in {split} split; obtain more teacher-reviewed examples first")
    return records


def main():
    parser = argparse.ArgumentParser(description="Train an experimental LoRA adapter from reviewed Iraqi curriculum examples.")
    parser.add_argument("--model", required=True, help="Explicit Hugging Face base-model ID or local model directory")
    parser.add_argument("--dataset", required=True, help="Reviewed SFT JSONL")
    parser.add_argument("--output", default="training/output/ustaz-lora")
    parser.add_argument("--epochs", type=float, default=2.0)
    parser.add_argument("--max-length", type=int, default=1024)
    parser.add_argument("--batch-size", type=int, default=1)
    parser.add_argument("--gradient-accumulation", type=int, default=8)
    parser.add_argument("--learning-rate", type=float, default=2e-4)
    parser.add_argument("--qlora", action="store_true", help="Use 4-bit QLoRA; requires a compatible CUDA GPU and bitsandbytes")
    parser.add_argument("--target-modules", default="q_proj,k_proj,v_proj,o_proj")
    parser.add_argument("--min-train-examples", type=int, default=10)
    parser.add_argument("--min-validation-examples", type=int, default=2)
    parser.add_argument("--seed", type=int, default=42)
    args = parser.parse_args()
    if args.epochs <= 0:
        parser.error("--epochs must be greater than zero")
    if args.max_length < 16:
        parser.error("--max-length must be at least 16 tokens")
    if args.batch_size < 1 or args.gradient_accumulation < 1:
        parser.error("--batch-size and --gradient-accumulation must be positive")
    if args.learning_rate <= 0:
        parser.error("--learning-rate must be greater than zero")
    if args.min_train_examples < 1 or args.min_validation_examples < 1:
        parser.error("minimum example counts must be positive")

    train_texts = load_records(args.dataset, "train")
    validation_texts = load_records(args.dataset, "validation")
    if len(train_texts) < args.min_train_examples or len(validation_texts) < args.min_validation_examples:
        raise SystemExit(
            f"Not enough reviewed examples: need at least {args.min_train_examples} train "
            f"and {args.min_validation_examples} validation records; got "
            f"{len(train_texts)} and {len(validation_texts)}."
        )

    import torch
    if not torch.cuda.is_available():
        raise SystemExit("Training requires an available CUDA GPU. No CPU fallback is attempted.")
    from peft import LoraConfig, get_peft_model, prepare_model_for_kbit_training
    from torch.utils.data import Dataset
    from transformers import (
        AutoModelForCausalLM, AutoTokenizer, DataCollatorForLanguageModeling,
        Trainer, TrainingArguments, set_seed,
    )
    set_seed(args.seed)

    tokenizer = AutoTokenizer.from_pretrained(args.model, use_fast=True)
    if tokenizer.pad_token is None:
        tokenizer.pad_token = tokenizer.eos_token

    class TextDataset(Dataset):
        def __init__(self, texts):
            self.items = [tokenizer(text, truncation=True, max_length=args.max_length) for text in texts]
        def __len__(self):
            return len(self.items)
        def __getitem__(self, index):
            return self.items[index]

    quantization = None
    if args.qlora:
        from transformers import BitsAndBytesConfig
        compute_dtype = torch.bfloat16 if torch.cuda.is_bf16_supported() else torch.float16
        quantization = BitsAndBytesConfig(
            load_in_4bit=True,
            bnb_4bit_quant_type="nf4",
            bnb_4bit_use_double_quant=True,
            bnb_4bit_compute_dtype=compute_dtype,
        )
    model_dtype = torch.bfloat16 if torch.cuda.is_bf16_supported() else torch.float16
    model = AutoModelForCausalLM.from_pretrained(
        args.model,
        device_map="auto",
        quantization_config=quantization,
        torch_dtype=model_dtype,
    )
    if args.qlora:
        model = prepare_model_for_kbit_training(model)
    model.config.use_cache = False
    target_modules = [x.strip() for x in args.target_modules.split(",") if x.strip()]
    if not target_modules:
        raise SystemExit("At least one LoRA target module is required.")
    model = get_peft_model(model, LoraConfig(
        r=16, lora_alpha=32, lora_dropout=0.05, bias="none",
        task_type="CAUSAL_LM", target_modules=target_modules,
    ))
    model.print_trainable_parameters()

    training_args = TrainingArguments(
        output_dir=args.output,
        num_train_epochs=args.epochs,
        per_device_train_batch_size=args.batch_size,
        per_device_eval_batch_size=1,
        gradient_accumulation_steps=args.gradient_accumulation,
        learning_rate=args.learning_rate,
        logging_steps=5,
        eval_strategy="epoch",
        save_strategy="epoch",
        load_best_model_at_end=True,
        report_to="none",
        fp16=not torch.cuda.is_bf16_supported(),
        bf16=torch.cuda.is_bf16_supported(),
        gradient_checkpointing=True,
        optim="paged_adamw_8bit" if args.qlora else "adamw_torch",
        seed=args.seed,
    )
    trainer = Trainer(
        model=model,
        args=training_args,
        train_dataset=TextDataset(train_texts),
        eval_dataset=TextDataset(validation_texts),
        data_collator=DataCollatorForLanguageModeling(tokenizer=tokenizer, mlm=False),
    )
    trainer.train()
    metrics = trainer.evaluate()
    Path(args.output).mkdir(parents=True, exist_ok=True)
    trainer.save_model(args.output)
    tokenizer.save_pretrained(args.output)
    manifest = {
        "base_model": args.model,
        "dataset": str(Path(args.dataset)),
        "dataset_sha256": hashlib.sha256(Path(args.dataset).read_bytes()).hexdigest(),
        "train_examples": len(train_texts),
        "validation_examples": len(validation_texts),
        "epochs": args.epochs,
        "max_length": args.max_length,
        "learning_rate": args.learning_rate,
        "seed": args.seed,
        "qlora": args.qlora,
        "target_modules": target_modules,
        "evaluation_metrics": metrics,
        "warning": "Experimental adapter only. Evaluate on the separate held-out test split and teacher review before deployment.",
    }
    Path(args.output, "training_manifest.json").write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    print(json.dumps(manifest, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
