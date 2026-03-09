"""
CanopyAI — GAT Model Training Pipeline
Trains the Grid Attention Transformer on Sentinel-2 + forest cover labels.

Usage:
    python -m ml.pipelines.train \
        --data_dir /path/to/dataset \
        --output_dir /path/to/save/weights \
        --epochs 50 \
        --batch_size 8 \
        --lr 1e-4
"""
import argparse
import json
import os
import time
from pathlib import Path
from typing import Dict, List, Tuple, Optional

import numpy as np
import torch
import torch.nn as nn
import torch.optim as optim
from torch.utils.data import Dataset, DataLoader, random_split
from torch.optim.lr_scheduler import CosineAnnealingLR
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from loguru import logger

from ml.models.gat_model import GridAttentionTransformer, NUM_CLASSES, LAND_COVER_CLASSES


# ─── DATASET ──────────────────────────────
class Sentinel2ForestDataset(Dataset):
    """
    Dataset of multi-temporal Sentinel-2 patches with land cover labels.

    Expected directory structure:
        data_dir/
            samples/
                sample_001/
                    t0.npy   ← band arrays (C, H, W) — oldest
                    t1.npy
                    t2.npy
                    t3.npy
                    t4.npy
                    t5.npy   ← most recent
                    label.npy ← (H, W) pixel-wise class labels 0-5
                    meta.json ← area_ha, date, location, etc.
                sample_002/
                    ...
    """

    def __init__(
        self,
        data_dir:    str,
        patch_size:  int = 256,
        num_timesteps: int = 6,
        augment:     bool = True,
    ):
        self.data_dir    = Path(data_dir)
        self.patch_size  = patch_size
        self.num_timesteps = num_timesteps
        self.augment     = augment
        self.samples     = self._discover_samples()
        logger.info(f"Dataset: {len(self.samples)} samples from {data_dir}")

    def _discover_samples(self) -> List[Path]:
        samples_dir = self.data_dir / "samples"
        if not samples_dir.exists():
            logger.warning(f"No samples/ dir found at {self.data_dir}. Using synthetic data.")
            return []
        return sorted([d for d in samples_dir.iterdir() if d.is_dir()])

    def __len__(self) -> int:
        # If no real data, return synthetic dataset size for demo
        return max(len(self.samples), 100)

    def __getitem__(self, idx: int) -> Tuple[torch.Tensor, torch.Tensor, torch.Tensor]:
        """
        Returns:
            x:     (T, C, H, W) — multi-temporal band arrays
            label: (H, W)       — pixel-wise land cover class
            mask:  (T,)         — temporal padding mask (all False = no padding)
        """
        if idx < len(self.samples):
            return self._load_real_sample(self.samples[idx])
        else:
            return self._generate_synthetic_sample()

    def _load_real_sample(self, sample_dir: Path) -> Tuple[torch.Tensor, torch.Tensor, torch.Tensor]:
        """Load a real sample from disk."""
        bands = []
        for t in range(self.num_timesteps):
            npy_path = sample_dir / f"t{t}.npy"
            if npy_path.exists():
                arr = np.load(npy_path).astype(np.float32)
                arr = self._normalize_bands(arr)
            else:
                # Missing timestep → zero-pad
                arr = np.zeros((10, self.patch_size, self.patch_size), dtype=np.float32)
            arr = self._resize(arr)
            bands.append(arr)

        label_path = sample_dir / "label.npy"
        label = np.load(label_path).astype(np.int64) if label_path.exists() else \
                np.zeros((self.patch_size, self.patch_size), dtype=np.int64)
        label = self._resize_label(label)

        x     = torch.from_numpy(np.stack(bands))     # (T, C, H, W)
        label = torch.from_numpy(label)                # (H, W)
        mask  = torch.zeros(self.num_timesteps, dtype=torch.bool)

        if self.augment:
            x, label = self._augment(x, label)

        return x, label, mask

    def _generate_synthetic_sample(self) -> Tuple[torch.Tensor, torch.Tensor, torch.Tensor]:
        """
        Generate realistic synthetic training data.
        Used when no real dataset is available — enough to validate the model.
        """
        T, C, H, W = self.num_timesteps, 10, self.patch_size, self.patch_size

        # Create a synthetic "scene" with forest, agriculture, water patches
        scene = np.zeros((H, W), dtype=np.int64)
        # Forest (class 0): large central region
        scene[30:200, 30:200] = 0
        # Agriculture (class 2): lower-right
        scene[150:256, 150:256] = 2
        # Water (class 4): strip
        scene[100:130, :] = 4
        # Urban (class 3): small corner
        scene[200:256, 0:60] = 3
        # Degraded forest (class 1): forest edges
        scene[28:32, 28:202] = 1
        scene[198:202, 28:202] = 1

        bands = []
        for t in range(T):
            arr = np.random.rand(C, H, W).astype(np.float32) * 0.3

            # NDVI-like band (index 7) — high in forest, low in urban
            ndvi_layer = np.zeros((H, W), dtype=np.float32)
            ndvi_layer[scene == 0] = np.random.uniform(0.6, 0.85, (scene == 0).sum())
            ndvi_layer[scene == 1] = np.random.uniform(0.3, 0.55, (scene == 1).sum())
            ndvi_layer[scene == 2] = np.random.uniform(0.2, 0.45, (scene == 2).sum())
            ndvi_layer[scene == 3] = np.random.uniform(0.05, 0.15, (scene == 3).sum())
            ndvi_layer[scene == 4] = np.random.uniform(-0.1, 0.1,  (scene == 4).sum())
            arr[7] = ndvi_layer

            # Add temporal degradation (simulate deforestation over time)
            if t > 3:
                arr[7, 170:200, 30:80] *= 0.5  # deforestation in later timesteps

            bands.append(arr)

        x     = torch.from_numpy(np.stack(bands))
        label = torch.from_numpy(scene)
        mask  = torch.zeros(T, dtype=torch.bool)
        return x, label, mask

    def _normalize_bands(self, arr: np.ndarray) -> np.ndarray:
        """Per-band min-max normalization."""
        for b in range(arr.shape[0]):
            bmin, bmax = arr[b].min(), arr[b].max()
            if bmax > bmin:
                arr[b] = (arr[b] - bmin) / (bmax - bmin)
        return arr

    def _resize(self, arr: np.ndarray) -> np.ndarray:
        """Resize to patch_size x patch_size."""
        import cv2
        _, H, W = arr.shape
        if H == self.patch_size and W == self.patch_size:
            return arr
        resized = np.stack([
            cv2.resize(arr[c], (self.patch_size, self.patch_size), interpolation=cv2.INTER_LINEAR)
            for c in range(arr.shape[0])
        ])
        return resized

    def _resize_label(self, label: np.ndarray) -> np.ndarray:
        import cv2
        if label.shape == (self.patch_size, self.patch_size):
            return label
        return cv2.resize(
            label.astype(np.float32),
            (self.patch_size, self.patch_size),
            interpolation=cv2.INTER_NEAREST,
        ).astype(np.int64)

    def _augment(
        self, x: torch.Tensor, label: torch.Tensor
    ) -> Tuple[torch.Tensor, torch.Tensor]:
        """Random flips and rotations for data augmentation."""
        if torch.rand(1) > 0.5:   # Horizontal flip
            x     = torch.flip(x, dims=[-1])
            label = torch.flip(label, dims=[-1])
        if torch.rand(1) > 0.5:   # Vertical flip
            x     = torch.flip(x, dims=[-2])
            label = torch.flip(label, dims=[-2])
        k = torch.randint(0, 4, (1,)).item()  # Random 90° rotation
        if k > 0:
            x     = torch.rot90(x, k=k, dims=[-2, -1])
            label = torch.rot90(label, k=k, dims=[-2, -1])
        return x, label


# ─── LOSS FUNCTION ────────────────────────
class CombinedLoss(nn.Module):
    """
    Combines cross-entropy (land cover) + binary cross-entropy (risk prediction).
    """
    def __init__(self, num_classes: int = NUM_CLASSES, ce_weight: float = 0.7):
        super().__init__()
        self.ce       = nn.CrossEntropyLoss(ignore_index=-1)
        self.bce      = nn.BCELoss()
        self.ce_weight = ce_weight

    def forward(
        self,
        logits: torch.Tensor,      # (B, C, H, W)
        risk:   torch.Tensor,      # (B, 1)
        labels: torch.Tensor,      # (B, H, W)
        risk_gt: torch.Tensor,     # (B, 1) — ground-truth risk
    ) -> Tuple[torch.Tensor, Dict]:
        ce_loss  = self.ce(logits, labels)
        bce_loss = self.bce(risk, risk_gt)
        total    = self.ce_weight * ce_loss + (1 - self.ce_weight) * bce_loss
        return total, {"ce_loss": ce_loss.item(), "risk_loss": bce_loss.item()}


# ─── METRICS ──────────────────────────────
def compute_metrics(logits: torch.Tensor, labels: torch.Tensor) -> Dict[str, float]:
    """Compute pixel accuracy and per-class IoU."""
    preds = logits.argmax(dim=1)                    # (B, H, W)
    valid = labels >= 0

    # Overall accuracy
    correct  = (preds[valid] == labels[valid]).sum().item()
    total    = valid.sum().item()
    accuracy = correct / total if total > 0 else 0.0

    # Mean IoU
    ious = []
    for cls in range(NUM_CLASSES):
        pred_c  = preds == cls
        label_c = labels == cls
        intersect = (pred_c & label_c & valid).sum().item()
        union     = ((pred_c | label_c) & valid).sum().item()
        if union > 0:
            ious.append(intersect / union)

    return {
        "accuracy": round(accuracy, 4),
        "mean_iou": round(sum(ious) / len(ious) if ious else 0.0, 4),
    }


# ─── TRAINER ──────────────────────────────
class GATTrainer:

    def __init__(self, args):
        self.args   = args
        self.device = torch.device(
            "cuda" if torch.cuda.is_available() and not args.cpu else "cpu"
        )
        logger.info(f"Training on: {self.device}")

        # Model
        self.model = GridAttentionTransformer(
            embed_dim=args.embed_dim,
            num_heads=args.num_heads,
            num_layers=args.num_layers,
        ).to(self.device)

        # Optimizer + scheduler
        self.optimizer = optim.AdamW(
            self.model.parameters(),
            lr=args.lr,
            weight_decay=1e-4,
        )
        self.criterion = CombinedLoss()
        self.history: Dict[str, List] = {
            "train_loss": [], "val_loss": [], "val_accuracy": [], "val_iou": []
        }

    def train(self):
        # ── Dataset ──
        dataset = Sentinel2ForestDataset(
            data_dir=self.args.data_dir,
            patch_size=self.args.patch_size,
            augment=True,
        )
        val_size   = max(1, int(0.15 * len(dataset)))
        train_size = len(dataset) - val_size
        train_ds, val_ds = random_split(dataset, [train_size, val_size])

        train_loader = DataLoader(
            train_ds, batch_size=self.args.batch_size,
            shuffle=True, num_workers=self.args.workers, pin_memory=True,
        )
        val_loader = DataLoader(
            val_ds, batch_size=self.args.batch_size,
            shuffle=False, num_workers=self.args.workers,
        )

        scheduler = CosineAnnealingLR(
            self.optimizer, T_max=self.args.epochs, eta_min=1e-6
        )

        best_val_loss = float("inf")
        output_dir    = Path(self.args.output_dir)
        output_dir.mkdir(parents=True, exist_ok=True)

        logger.info(
            f"Training: {train_size} samples | Validation: {val_size} samples | "
            f"Epochs: {self.args.epochs}"
        )

        for epoch in range(1, self.args.epochs + 1):
            t0         = time.time()
            train_loss = self._train_epoch(train_loader)
            val_metrics = self._val_epoch(val_loader)
            scheduler.step()

            elapsed = time.time() - t0
            self.history["train_loss"].append(train_loss)
            self.history["val_loss"].append(val_metrics["loss"])
            self.history["val_accuracy"].append(val_metrics["accuracy"])
            self.history["val_iou"].append(val_metrics["mean_iou"])

            logger.info(
                f"Epoch {epoch:03d}/{self.args.epochs} | "
                f"Train Loss: {train_loss:.4f} | "
                f"Val Loss: {val_metrics['loss']:.4f} | "
                f"Val Acc: {val_metrics['accuracy']:.4f} | "
                f"Val IoU: {val_metrics['mean_iou']:.4f} | "
                f"LR: {scheduler.get_last_lr()[0]:.2e} | "
                f"Time: {elapsed:.1f}s"
            )

            # Save best model
            if val_metrics["loss"] < best_val_loss:
                best_val_loss = val_metrics["loss"]
                self._save_checkpoint(output_dir / "gat_model_best.pth", epoch, val_metrics)
                logger.info(f"  ↑ New best model saved (val_loss={best_val_loss:.4f})")

            # Save periodic checkpoint
            if epoch % self.args.save_every == 0:
                self._save_checkpoint(
                    output_dir / f"gat_model_epoch{epoch:03d}.pth", epoch, val_metrics
                )

        # Final save
        self._save_checkpoint(output_dir / "gat_model.pth", self.args.epochs, val_metrics)
        self._save_training_curves(output_dir)
        self._save_history(output_dir)
        logger.info(f"Training complete. Best val_loss: {best_val_loss:.4f}")

    def _train_epoch(self, loader: DataLoader) -> float:
        self.model.train()
        total_loss = 0.0

        for batch_idx, (x, labels, mask) in enumerate(loader):
            x      = x.to(self.device)
            labels = labels.to(self.device)
            mask   = mask.to(self.device)

            # Ground-truth risk = fraction of deforested pixels
            forest_pixels = (labels == 0).float().mean(dim=[1, 2], keepdim=True)
            risk_gt = (1 - forest_pixels).view(-1, 1).to(self.device)

            self.optimizer.zero_grad()
            logits, risk = self.model(x, temporal_mask=mask)
            loss, _ = self.criterion(logits, risk, labels, risk_gt)
            loss.backward()

            # Gradient clipping
            nn.utils.clip_grad_norm_(self.model.parameters(), max_norm=1.0)
            self.optimizer.step()

            total_loss += loss.item()

            if (batch_idx + 1) % 10 == 0:
                logger.debug(
                    f"  Batch {batch_idx+1}/{len(loader)} loss={loss.item():.4f}"
                )

        return total_loss / len(loader)

    @torch.no_grad()
    def _val_epoch(self, loader: DataLoader) -> Dict:
        self.model.eval()
        total_loss = 0.0
        all_logits, all_labels = [], []

        for x, labels, mask in loader:
            x      = x.to(self.device)
            labels = labels.to(self.device)
            mask   = mask.to(self.device)
            forest_pixels = (labels == 0).float().mean(dim=[1, 2], keepdim=True)
            risk_gt = (1 - forest_pixels).view(-1, 1).to(self.device)

            logits, risk = self.model(x, temporal_mask=mask)
            loss, _      = self.criterion(logits, risk, labels, risk_gt)
            total_loss  += loss.item()
            all_logits.append(logits.cpu())
            all_labels.append(labels.cpu())

        all_logits = torch.cat(all_logits)
        all_labels = torch.cat(all_labels)
        metrics    = compute_metrics(all_logits, all_labels)
        metrics["loss"] = total_loss / len(loader)
        return metrics

    def _save_checkpoint(self, path: Path, epoch: int, metrics: Dict):
        torch.save({
            "epoch":             epoch,
            "model_state_dict":  self.model.state_dict(),
            "optimizer_state_dict": self.optimizer.state_dict(),
            "val_loss":          metrics.get("loss", 0),
            "val_accuracy":      metrics.get("accuracy", 0),
            "val_iou":           metrics.get("mean_iou", 0),
            "version":           "GAT-v1.0",
            "config": {
                "embed_dim":  self.args.embed_dim,
                "num_heads":  self.args.num_heads,
                "num_layers": self.args.num_layers,
                "patch_size": self.args.patch_size,
            }
        }, path)

    def _save_training_curves(self, output_dir: Path):
        fig, axes = plt.subplots(1, 3, figsize=(15, 4))
        epochs = range(1, len(self.history["train_loss"]) + 1)

        axes[0].plot(epochs, self.history["train_loss"], label="Train")
        axes[0].plot(epochs, self.history["val_loss"], label="Val")
        axes[0].set_title("Loss"); axes[0].legend(); axes[0].grid(True, alpha=0.3)

        axes[1].plot(epochs, self.history["val_accuracy"], color="green")
        axes[1].set_title("Val Accuracy"); axes[1].set_ylim(0, 1); axes[1].grid(True, alpha=0.3)

        axes[2].plot(epochs, self.history["val_iou"], color="blue")
        axes[2].set_title("Val Mean IoU"); axes[2].set_ylim(0, 1); axes[2].grid(True, alpha=0.3)

        fig.tight_layout()
        fig.savefig(output_dir / "training_curves.png", dpi=150)
        plt.close(fig)
        logger.info(f"Training curves saved to {output_dir}/training_curves.png")

    def _save_history(self, output_dir: Path):
        with open(output_dir / "training_history.json", "w") as f:
            json.dump(self.history, f, indent=2)


# ─── CLI ENTRY POINT ──────────────────────
def parse_args():
    p = argparse.ArgumentParser(description="Train CanopyAI GAT model")
    p.add_argument("--data_dir",    default="./ml/data",        help="Training data directory")
    p.add_argument("--output_dir",  default="./ml_models",      help="Save checkpoints here")
    p.add_argument("--epochs",      type=int,   default=50)
    p.add_argument("--batch_size",  type=int,   default=4)
    p.add_argument("--lr",          type=float, default=1e-4)
    p.add_argument("--embed_dim",   type=int,   default=256)
    p.add_argument("--num_heads",   type=int,   default=8)
    p.add_argument("--num_layers",  type=int,   default=6)
    p.add_argument("--patch_size",  type=int,   default=256)
    p.add_argument("--workers",     type=int,   default=4)
    p.add_argument("--save_every",  type=int,   default=10)
    p.add_argument("--cpu",         action="store_true", help="Force CPU training")
    return p.parse_args()


if __name__ == "__main__":
    args    = parse_args()
    trainer = GATTrainer(args)
    trainer.train()
