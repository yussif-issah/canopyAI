"""
CanopyAI — Grid Attention Transformer (GAT) Model
Spatio-temporal model for vegetation risk analysis
Based on: "Grid Attention Transformer (GAT): A Transformer-Based Model
for Spatio-Temporal Vegetation Risk Analysis" — Gyanko Issah Yussif et al.
"""
import torch
import torch.nn as nn
import torch.nn.functional as F
import numpy as np
from typing import Dict, Optional, Tuple
from loguru import logger

from app.core.config import settings


# ─── LAND COVER CLASSES ──────────────────
LAND_COVER_CLASSES = {
    0: "forest",
    1: "degraded_forest",
    2: "agriculture",
    3: "urban",
    4: "water",
    5: "bare_soil",
}

NUM_CLASSES   = len(LAND_COVER_CLASSES)
NUM_BANDS     = 10   # Sentinel-2 bands used as input
TEMPORAL_STEPS = 6   # Number of time steps (months) for temporal attention
PATCH_SIZE    = 16   # Spatial patch size for grid attention


# ─── POSITIONAL ENCODING ──────────────────
class TemporalPositionalEncoding(nn.Module):
    """Sinusoidal positional encoding for temporal dimension."""
    def __init__(self, d_model: int, max_len: int = 100):
        super().__init__()
        pe = torch.zeros(max_len, d_model)
        pos = torch.arange(0, max_len, dtype=torch.float).unsqueeze(1)
        div = torch.exp(torch.arange(0, d_model, 2).float() * (-np.log(10000.0) / d_model))
        pe[:, 0::2] = torch.sin(pos * div)
        pe[:, 1::2] = torch.cos(pos * div)
        self.register_buffer("pe", pe.unsqueeze(0))

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        return x + self.pe[:, : x.size(1)]


# ─── SPATIAL GRID ATTENTION ───────────────
class SpatialGridAttention(nn.Module):
    """
    Grid-based spatial self-attention.
    Divides the spatial feature map into a grid and applies
    attention within and across grid cells.
    """
    def __init__(self, embed_dim: int, num_heads: int = 8, patch_size: int = PATCH_SIZE):
        super().__init__()
        self.patch_size = patch_size
        self.attention  = nn.MultiheadAttention(embed_dim, num_heads, batch_first=True)
        self.norm       = nn.LayerNorm(embed_dim)
        self.patch_embed = nn.Conv2d(embed_dim, embed_dim, kernel_size=patch_size, stride=patch_size)

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        B, C, H, W = x.shape
        # Create grid patches
        patches = self.patch_embed(x)                       # B, C, H/P, W/P
        gH, gW  = patches.shape[2], patches.shape[3]
        patches = patches.flatten(2).transpose(1, 2)        # B, N_patches, C
        # Self-attention across grid patches
        attn_out, _ = self.attention(patches, patches, patches)
        out = self.norm(patches + attn_out)
        # Reshape back
        out = out.transpose(1, 2).reshape(B, C, gH, gW)
        out = F.interpolate(out, size=(H, W), mode="bilinear", align_corners=False)
        return out


# ─── TEMPORAL ATTENTION BLOCK ─────────────
class TemporalAttentionBlock(nn.Module):
    """
    Transformer encoder block for temporal patterns.
    Attends across T time steps to capture seasonal and trend patterns.
    """
    def __init__(self, embed_dim: int, num_heads: int = 8, ff_dim: int = 2048, dropout: float = 0.1):
        super().__init__()
        self.attention = nn.MultiheadAttention(embed_dim, num_heads, dropout=dropout, batch_first=True)
        self.ff        = nn.Sequential(
            nn.Linear(embed_dim, ff_dim),
            nn.GELU(),
            nn.Dropout(dropout),
            nn.Linear(ff_dim, embed_dim),
        )
        self.norm1 = nn.LayerNorm(embed_dim)
        self.norm2 = nn.LayerNorm(embed_dim)
        self.drop  = nn.Dropout(dropout)

    def forward(self, x: torch.Tensor, mask: Optional[torch.Tensor] = None) -> torch.Tensor:
        # Temporal self-attention
        attn, _ = self.attention(x, x, x, key_padding_mask=mask)
        x = self.norm1(x + self.drop(attn))
        # Feed-forward
        x = self.norm2(x + self.drop(self.ff(x)))
        return x


# ─── GRID ATTENTION TRANSFORMER ───────────
class GridAttentionTransformer(nn.Module):
    """
    Full GAT model: spatial grid attention + temporal transformer.

    Input:  (B, T, C, H, W) — batch, time_steps, bands, height, width
    Output: (B, num_classes, H, W) — land cover classification per pixel
            (B, 1) — forest risk score 0-1
    """

    def __init__(
        self,
        in_channels:    int = NUM_BANDS,
        embed_dim:      int = 256,
        num_heads:      int = 8,
        num_layers:     int = 6,
        num_classes:    int = NUM_CLASSES,
        temporal_steps: int = TEMPORAL_STEPS,
        patch_size:     int = PATCH_SIZE,
        dropout:        float = 0.1,
    ):
        super().__init__()
        self.embed_dim      = embed_dim
        self.temporal_steps = temporal_steps

        # Band embedding — project spectral bands to embed_dim
        self.band_embedding = nn.Sequential(
            nn.Conv2d(in_channels, embed_dim // 2, kernel_size=3, padding=1),
            nn.BatchNorm2d(embed_dim // 2),
            nn.GELU(),
            nn.Conv2d(embed_dim // 2, embed_dim, kernel_size=3, padding=1),
            nn.BatchNorm2d(embed_dim),
            nn.GELU(),
        )

        # Spatial grid attention
        self.spatial_attention = SpatialGridAttention(embed_dim, num_heads, patch_size)

        # Temporal positional encoding + transformer
        self.temporal_pos_enc = TemporalPositionalEncoding(embed_dim)
        self.temporal_blocks  = nn.ModuleList([
            TemporalAttentionBlock(embed_dim, num_heads, embed_dim * 4, dropout)
            for _ in range(num_layers)
        ])

        # Fusion — combine spatial and temporal features
        self.fusion = nn.Sequential(
            nn.Conv2d(embed_dim * 2, embed_dim, kernel_size=1),
            nn.BatchNorm2d(embed_dim),
            nn.GELU(),
        )

        # Decoder — upsample to full resolution classification
        self.decoder = nn.Sequential(
            nn.Conv2d(embed_dim, embed_dim // 2, kernel_size=3, padding=1),
            nn.BatchNorm2d(embed_dim // 2),
            nn.GELU(),
            nn.Conv2d(embed_dim // 2, embed_dim // 4, kernel_size=3, padding=1),
            nn.BatchNorm2d(embed_dim // 4),
            nn.GELU(),
            nn.Conv2d(embed_dim // 4, num_classes, kernel_size=1),
        )

        # Risk prediction head — forest loss risk score
        self.risk_head = nn.Sequential(
            nn.AdaptiveAvgPool2d(1),
            nn.Flatten(),
            nn.Linear(embed_dim, 128),
            nn.GELU(),
            nn.Dropout(dropout),
            nn.Linear(128, 32),
            nn.GELU(),
            nn.Linear(32, 1),
            nn.Sigmoid(),
        )

        self._init_weights()

    def _init_weights(self):
        for m in self.modules():
            if isinstance(m, (nn.Conv2d, nn.Linear)):
                nn.init.xavier_uniform_(m.weight)
                if m.bias is not None:
                    nn.init.zeros_(m.bias)

    def forward(
        self,
        x: torch.Tensor,
        temporal_mask: Optional[torch.Tensor] = None,
    ) -> Tuple[torch.Tensor, torch.Tensor]:
        """
        Args:
            x: Input tensor (B, T, C, H, W)
            temporal_mask: Padding mask for temporal attention (B, T)
        Returns:
            logits: (B, num_classes, H, W)
            risk:   (B, 1) — forest loss risk 0-1
        """
        B, T, C, H, W = x.shape

        # ── Spatial encoding (per time step) ──
        # Reshape to process all time steps in parallel
        x_flat    = x.view(B * T, C, H, W)
        spatial   = self.band_embedding(x_flat)                 # BT, D, H, W
        spatial   = self.spatial_attention(spatial)             # BT, D, H, W
        D         = spatial.shape[1]
        spatial   = spatial.view(B, T, D, H, W)

        # ── Temporal encoding ──
        # Flatten spatial for temporal attention: treat H*W as separate "pixels"
        # Pool spatial to a single vector per time step for temporal attention
        temporal_feat = spatial.mean(dim=[3, 4])                # B, T, D
        temporal_feat = self.temporal_pos_enc(temporal_feat)
        for block in self.temporal_blocks:
            temporal_feat = block(temporal_feat, temporal_mask)

        # Take the last time step as the "current" temporal context
        temporal_ctx = temporal_feat[:, -1, :]                  # B, D

        # ── Fusion ──
        # Expand temporal context back to spatial dimensions
        current_spatial = spatial[:, -1, :, :, :]               # B, D, H, W
        temporal_expanded = temporal_ctx.unsqueeze(-1).unsqueeze(-1).expand_as(current_spatial)
        fused = torch.cat([current_spatial, temporal_expanded], dim=1)  # B, 2D, H, W
        fused = self.fusion(fused)                              # B, D, H, W

        # ── Classification ──
        logits = self.decoder(fused)                            # B, num_classes, H, W

        # ── Risk prediction ──
        risk = self.risk_head(fused)                            # B, 1

        return logits, risk


# ─── INFERENCE SERVICE ────────────────────
class ModelInferenceService:
    """
    Handles loading and running the trained GAT model for production inference.
    """
    _model: Optional[GridAttentionTransformer] = None
    _device: Optional[torch.device] = None

    @classmethod
    def load_model(cls) -> GridAttentionTransformer:
        """Load the trained model weights."""
        if cls._model is not None:
            return cls._model

        cls._device = torch.device(settings.MODEL_DEVICE)
        cls._model  = GridAttentionTransformer()

        try:
            checkpoint = torch.load(settings.MODEL_PATH, map_location=cls._device)
            if "model_state_dict" in checkpoint:
                cls._model.load_state_dict(checkpoint["model_state_dict"])
                logger.info(f"Loaded model checkpoint v{checkpoint.get('version', 'unknown')}")
            else:
                cls._model.load_state_dict(checkpoint)
            logger.info(f"GAT model loaded from {settings.MODEL_PATH}")
        except FileNotFoundError:
            logger.warning(f"Model weights not found at {settings.MODEL_PATH}. Using random weights (demo mode).")
        except Exception as e:
            logger.error(f"Model loading error: {e}. Using random weights.")

        cls._model.to(cls._device)
        cls._model.eval()
        return cls._model

    @classmethod
    def prepare_input(
        cls,
        band_arrays:    List[np.ndarray],     # List of T arrays, each (C, H, W)
        patch_size:     int = 256,
    ) -> torch.Tensor:
        """
        Prepare satellite band arrays for model input.
        Args:
            band_arrays: List of numpy arrays, one per time step (C, H, W)
        Returns:
            Tensor of shape (1, T, C, H, W) ready for inference
        """
        processed = []
        for arr in band_arrays:
            # Resize to patch_size x patch_size
            arr_float = arr.astype(np.float32)
            # Normalize each band to 0-1
            for b in range(arr_float.shape[0]):
                band    = arr_float[b]
                b_min   = band.min()
                b_max   = band.max()
                if b_max > b_min:
                    arr_float[b] = (band - b_min) / (b_max - b_min)
            tensor = torch.from_numpy(arr_float).unsqueeze(0)  # 1, C, H, W
            tensor = F.interpolate(tensor, size=(patch_size, patch_size), mode="bilinear", align_corners=False)
            processed.append(tensor.squeeze(0))

        # Stack time steps: (T, C, H, W) -> (1, T, C, H, W)
        return torch.stack(processed, dim=0).unsqueeze(0)

    @classmethod
    @torch.no_grad()
    def run_inference(
        cls,
        band_arrays: List[np.ndarray],
        area_ha:     float = 1000.0,
    ) -> Dict:
        """
        Run full inference pipeline on satellite imagery.
        Returns land cover classification and risk assessment.
        """
        model = cls.load_model()

        input_tensor = cls.prepare_input(band_arrays)
        input_tensor = input_tensor.to(cls._device)

        start = torch.cuda.Event(enable_timing=True) if cls._device.type == "cuda" else None
        end   = torch.cuda.Event(enable_timing=True) if cls._device.type == "cuda" else None

        import time
        t0 = time.time()

        logits, risk = model(input_tensor)

        t1 = time.time()
        processing_time = t1 - t0

        # ── Land cover classification ──
        probs      = F.softmax(logits, dim=1).squeeze(0)   # (num_classes, H, W)
        pred_class = logits.argmax(dim=1).squeeze(0)        # (H, W)

        # Compute pixel counts per class
        total_pixels = pred_class.numel()
        class_pixels = {}
        for class_id, class_name in LAND_COVER_CLASSES.items():
            count = (pred_class == class_id).sum().item()
            class_pixels[class_name] = count

        # Convert pixel counts to hectares
        pixel_ha = area_ha / total_pixels
        land_cover_ha = {k: round(v * pixel_ha, 2) for k, v in class_pixels.items()}

        forest_total = land_cover_ha.get("forest", 0) + land_cover_ha.get("degraded_forest", 0)
        forest_pct   = round((forest_total / area_ha) * 100, 1) if area_ha > 0 else 0.0

        # ── Risk assessment ──
        risk_score   = risk.squeeze().item()
        risk_level   = (
            "critical" if risk_score > 0.75 else
            "high"     if risk_score > 0.50 else
            "medium"   if risk_score > 0.25 else
            "low"
        )

        # ── Predicted future loss ──
        # Simple projection: risk-adjusted exponential model
        predicted_30d  = round(forest_total * risk_score * 0.03, 2)  # ~3% max monthly loss
        predicted_90d  = round(forest_total * risk_score * 0.08, 2)

        # ── Confidence ──
        confidence = float(probs.max(dim=0).values.mean().item())

        return {
            "land_cover_ha":     land_cover_ha,
            "forest_cover_pct":  forest_pct,
            "risk_level":        risk_level,
            "risk_score":        round(risk_score, 4),
            "predicted_loss_30d_ha": predicted_30d,
            "predicted_loss_90d_ha": predicted_90d,
            "confidence_score":  round(confidence, 4),
            "processing_time_s": round(processing_time, 3),
            "model_version":     "GAT-v1.0",
        }

    @classmethod
    def generate_demo_inference(cls, area_ha: float = 1000.0) -> Dict:
        """Generate realistic demo inference results."""
        import random
        forest_pct = round(random.uniform(55, 82), 1)
        risk_score = round(random.uniform(0.1, 0.7), 4)
        forest_ha  = area_ha * (forest_pct / 100)

        return {
            "land_cover_ha": {
                "forest":          round(forest_ha * 0.85, 2),
                "degraded_forest": round(forest_ha * 0.15, 2),
                "agriculture":     round(area_ha * 0.12, 2),
                "urban":           round(area_ha * 0.03, 2),
                "water":           round(area_ha * 0.02, 2),
                "bare_soil":       round(area_ha * 0.03, 2),
            },
            "forest_cover_pct":      forest_pct,
            "risk_level":            "high" if risk_score > 0.5 else "medium",
            "risk_score":            risk_score,
            "predicted_loss_30d_ha": round(forest_ha * risk_score * 0.03, 2),
            "predicted_loss_90d_ha": round(forest_ha * risk_score * 0.08, 2),
            "confidence_score":      round(random.uniform(0.78, 0.95), 4),
            "processing_time_s":     round(random.uniform(1.2, 4.5), 3),
            "model_version":         "GAT-v1.0-demo",
        }
