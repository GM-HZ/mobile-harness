# Build variants

`store` is the distribution shape: no signed-exec bypass, no runtime ELF loader,
no native overlay. `self` is the self-built shape (exec shim + `mh-exec` +
default overlay groups). `lab` pins every group for experiments.

`scripts/adaptation/variant_check.py` asserts a built HAP matches a variant:

```sh
python3 scripts/adaptation/variant_check.py --list
python3 scripts/adaptation/variant_check.py --variant store --hap <store-unsigned.hap>
python3 scripts/adaptation/variant_check.py --variant self  --hap <self-unsigned.hap>
```

The same assertions run in G4 after each variant build.

Store、self 和 lab 共用 `ptc-runtime-v1.zip`。G4 会核对 SHA-256、归档完整性、四个成员和旧散件是否已移除。AppGallery 沿用原生包的独立清单。
