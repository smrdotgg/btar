# Benchmark results

From [run 51413981920](https://github.com/smrdotgg/btar/actions/runs/51413981920) of the Bench workflow on 2026-12-23, at commit b2b6a98.

Tools take turns within each round. What they write stays in memory meanwhile, so that this times
programs and not disks. "result differs" means that an archive lists differently from GNU tar's, or that
an extracted tree isn't the same as the original in names, modes, times, links and contents.

## big on aarch64, Neoverse-N2

4 CPUs; tar (GNU tar) 1.35, bsdtar 3.7.2 - libarchive 3.7.2 zlib/1.3 liblzma/5.4.5 bz2lib/1.0.8 liblz4/1.9.4 libzstd/1.5.5  

#### big: 4 files, 2,694 MB

| create | seconds, median | best | against btar | CPU seconds | memory, MB |
|---|---:|---:|---:|---:|---:|
| btar | 0.432 | 0.417 | 1.00× | 0.86 | 7 |
| v0.2.0 | 0.705 | 0.686 | 1.63× | 0.70 | 5 |
| busybox | 0.792 | 0.782 | 1.83× | 0.79 | 2 |
| vaar | 1.149 | 1.141 | 2.66× | 1.17 | 5 |
| bsdtar | 1.301 | 1.287 | 3.01× | 1.30 | 7 |
| GNU tar | 1.406 | 1.383 | 3.25× | 1.41 | 3 |

| extract | seconds, median | best | against btar | CPU seconds | memory, MB |
|---|---:|---:|---:|---:|---:|
| btar | 0.264 | 0.253 | 1.00× | 0.75 | 11 |
| v0.2.0 | 0.403 | 0.385 | 1.53× | 1.55 | 10 |
| puntar (result differs) | 0.435 | 0.430 | 1.65× | 0.78 | 4 |
| busybox (result differs) | 0.785 | 0.775 | 2.98× | 0.78 | 2 |
| bsdtar | 0.923 | 0.912 | 3.50× | 0.92 | 6 |
| GNU tar | 1.448 | 1.444 | 5.49× | 1.45 | 3 |
| vaar | failed |

| list | seconds, median | best | against btar | CPU seconds | memory, MB |
|---|---:|---:|---:|---:|---:|
| busybox | 0.00102 | 0.00097 | 0.82× | 0.00 | 2 |
| btar | 0.00124 | 0.00115 | 1.00× | 0.00 | 4 |
| v0.2.0 | 0.00142 | 0.00133 | 1.15× | 0.00 | 4 |
| GNU tar | 0.00148 | 0.00137 | 1.19× | 0.00 | 3 |
| bsdtar | 0.00274 | 0.00271 | 2.22× | 0.00 | 6 |

| create-gz | seconds, median | best | against btar | CPU seconds | memory, MB | size, MB |
|---|---:|---:|---:|---:|---:|---:|
| btar | 6.141 | 6.107 | 1.00× | 24.41 | 29 | 775.5 |
| v0.2.0 | 6.340 | 6.314 | 1.03× | 24.32 | 30 | 775.5 |
| GNU tar + pigz | 11.658 | 11.448 | 1.90× | 44.41 | 6 | 777.4 |
| bsdtar | 41.973 | 41.973 | 6.84× | 41.97 | 7 | 777.5 |
| GNU tar | 44.756 | 44.756 | 7.29× | 45.85 | 3 | 777.7 |
| busybox | 44.834 | 44.834 | 7.30× | 45.09 | 2 | 777.7 |
| vaar | failed |

| extract-gz | seconds, median | best | against btar | CPU seconds | memory, MB |
|---|---:|---:|---:|---:|---:|
| btar | 1.509 | 1.494 | 1.00× | 3.91 | 123 |
| v0.2.0 | 1.522 | 1.500 | 1.01× | 3.97 | 121 |
| bsdtar | 3.388 | 3.374 | 2.25× | 3.39 | 7 |
| GNU tar + pigz | 3.619 | 3.606 | 2.40× | 7.11 | 3 |
| GNU tar | 9.788 | 9.769 | 6.49× | 11.50 | 3 |
| busybox (result differs) | 12.919 | 12.712 | 8.56× | 14.25 | 2 |
| vaar | failed |

| create-zst | seconds, median | best | against btar | CPU seconds | memory, MB | size, MB |
|---|---:|---:|---:|---:|---:|---:|
| btar | 1.589 | 1.569 | 1.00× | 6.22 | 96 | 737.7 |
| rargz (result differs) | 1.695 | 1.678 | 1.07× | 6.55 | 57 | 752.8 |
| bsdtar | 1.954 | 1.927 | 1.23× | 6.70 | 104 | 737.0 |
| v0.2.0 | 2.162 | 2.132 | 1.36× | 7.82 | 97 | 737.3 |
| GNU tar + zstd -T0 | 2.629 | 2.596 | 1.66× | 8.54 | 109 | 736.4 |
| GNU tar | 6.350 | 6.245 | 4.00× | 8.33 | 54 | 736.4 |

| extract-zst | seconds, median | best | against btar | CPU seconds | memory, MB |
|---|---:|---:|---:|---:|---:|
| btar | 1.207 | 1.165 | 1.00× | 2.78 | 22 |
| v0.2.0 | 1.214 | 1.191 | 1.01× | 2.76 | 23 |
| bsdtar | 2.255 | 2.208 | 1.87× | 2.25 | 9 |
| GNU tar | 2.284 | 2.262 | 1.89× | 4.60 | 7 |
| rargz (result differs) | 2.932 | 2.909 | 2.43× | 2.93 | 6 |

## big on x86_64, AMD EPYC 7763 64-Core Processor

4 CPUs; tar (GNU tar) 1.35, bsdtar 3.7.2 - libarchive 3.7.2 zlib/1.3 liblzma/5.4.5 bz2lib/1.0.8 liblz4/1.9.4 libzstd/1.5.5  

#### big: 4 files, 2,694 MB

| create | seconds, median | best | against btar | CPU seconds | memory, MB |
|---|---:|---:|---:|---:|---:|
| btar | 0.627 | 0.620 | 1.00× | 1.25 | 8 |
| busybox | 1.173 | 1.168 | 1.87× | 1.17 | 2 |
| v0.2.0 | 1.578 | 1.560 | 2.52× | 1.58 | 6 |
| vaar (result differs) | 1.604 | 1.596 | 2.56× | 1.67 | 6 |
| bsdtar | 2.038 | 2.032 | 3.25× | 2.04 | 7 |
| GNU tar | 2.185 | 2.164 | 3.48× | 2.18 | 3 |
| uutils tar (result differs) | 2.531 | 2.500 | 4.03× | 2.53 | 3 |

| extract | seconds, median | best | against btar | CPU seconds | memory, MB |
|---|---:|---:|---:|---:|---:|
| btar | 0.309 | 0.298 | 1.00× | 0.98 | 11 |
| v0.2.0 | 0.474 | 0.471 | 1.53× | 1.78 | 10 |
| puntar (result differs) | 0.565 | 0.548 | 1.83× | 1.04 | 4 |
| busybox (result differs) | 1.165 | 1.152 | 3.77× | 1.16 | 2 |
| bsdtar | 1.256 | 1.253 | 4.06× | 1.26 | 7 |
| GNU tar | 2.283 | 2.269 | 7.39× | 2.28 | 3 |
| uutils tar | failed |
| vaar | failed |

| list | seconds, median | best | against btar | CPU seconds | memory, MB |
|---|---:|---:|---:|---:|---:|
| busybox | 0.001 | 0.001 | 0.84× | 0.00 | 2 |
| btar | 0.001 | 0.001 | 1.00× | 0.00 | 5 |
| v0.2.0 | 0.001 | 0.001 | 1.21× | 0.00 | 5 |
| GNU tar | 0.002 | 0.001 | 1.30× | 0.00 | 3 |
| bsdtar | 0.003 | 0.003 | 2.61× | 0.00 | 7 |
| uutils tar | 0.228 | 0.226 | 194.18× | 0.23 | 3 |

| create-gz | seconds, median | best | against btar | CPU seconds | memory, MB | size, MB |
|---|---:|---:|---:|---:|---:|---:|
| btar | 12.141 | 12.069 | 1.00× | 48.34 | 30 | 775.5 |
| v0.2.0 | 12.323 | 12.196 | 1.01× | 47.72 | 30 | 775.5 |
| GNU tar + pigz | 19.560 | 19.529 | 1.61× | 77.31 | 6 | 777.4 |
| bsdtar | 55.010 | 55.010 | 4.53× | 55.01 | 7 | 777.5 |
| busybox | 58.663 | 58.663 | 4.83× | 59.22 | 2 | 777.7 |
| GNU tar | 58.855 | 58.855 | 4.85× | 60.27 | 3 | 777.7 |
| vaar | failed |

| extract-gz | seconds, median | best | against btar | CPU seconds | memory, MB |
|---|---:|---:|---:|---:|---:|
| v0.2.0 | 1.738 | 1.719 | 1.00× | 4.78 | 109 |
| btar | 1.742 | 1.736 | 1.00× | 4.81 | 109 |
| bsdtar | 4.628 | 4.613 | 2.66× | 4.63 | 7 |
| GNU tar + pigz | 5.552 | 5.526 | 3.19× | 11.80 | 3 |
| GNU tar | 11.880 | 11.678 | 6.82× | 14.77 | 3 |
| busybox (result differs) | 15.639 | 15.582 | 8.98× | 17.78 | 3 |
| vaar | failed |

| create-zst | seconds, median | best | against btar | CPU seconds | memory, MB | size, MB |
|---|---:|---:|---:|---:|---:|---:|
| rargz (result differs) | 2.494 | 2.466 | 0.99× | 9.71 | 75 | 752.9 |
| btar | 2.526 | 2.510 | 1.00× | 9.96 | 96 | 737.9 |
| bsdtar | 2.708 | 2.696 | 1.07× | 9.27 | 110 | 737.0 |
| v0.2.0 | 2.998 | 2.960 | 1.19× | 11.10 | 98 | 737.5 |
| GNU tar + zstd -T0 | 4.341 | 4.304 | 1.72× | 11.99 | 72 | 736.4 |
| GNU tar | 6.849 | 6.742 | 2.71× | 10.62 | 54 | 736.4 |

| extract-zst | seconds, median | best | against btar | CPU seconds | memory, MB |
|---|---:|---:|---:|---:|---:|
| btar | 1.477 | 1.472 | 1.00× | 4.23 | 22 |
| v0.2.0 | 1.479 | 1.472 | 1.00× | 4.24 | 22 |
| bsdtar | 2.565 | 2.535 | 1.74× | 2.56 | 9 |
| GNU tar | 3.543 | 3.477 | 2.40× | 7.17 | 7 |
| rargz (result differs) | 3.820 | 3.810 | 2.59× | 3.82 | 6 |

## kernel on aarch64, Neoverse-N2

4 CPUs; tar (GNU tar) 1.35, bsdtar 3.7.2 - libarchive 3.7.2 zlib/1.3 liblzma/5.4.5 bz2lib/1.0.8 liblz4/1.9.4 libzstd/1.5.5  

#### kernel: 86,668 files, 1,477 MB

| create | seconds, median | best | against btar | CPU seconds | memory, MB |
|---|---:|---:|---:|---:|---:|
| btar | 0.354 | 0.342 | 1.00× | 0.97 | 170 |
| v0.2.0 | 0.361 | 0.346 | 1.02× | 0.92 | 159 |
| busybox | 1.088 | 1.086 | 3.08× | 1.09 | 2 |
| GNU tar | 1.176 | 1.160 | 3.32× | 1.18 | 3 |
| vaar | 1.548 | 1.541 | 4.37× | 2.26 | 185 |
| bsdtar | 1.756 | 1.741 | 4.96× | 1.76 | 7 |

| extract | seconds, median | best | against btar | CPU seconds | memory, MB |
|---|---:|---:|---:|---:|---:|
| btar | 0.760 | 0.625 | 1.00× | 2.11 | 28 |
| v0.2.0 | 0.792 | 0.710 | 1.04× | 2.18 | 284 |
| puntar (result differs) | 1.326 | 1.269 | 1.74× | 3.66 | 9 |
| GNU tar | 1.952 | 1.880 | 2.57× | 1.82 | 3 |
| bsdtar | 2.850 | 2.796 | 3.75× | 2.72 | 8 |
| busybox (result differs) | 3.710 | 3.631 | 4.88× | 3.58 | 2 |
| vaar | failed |

| list | seconds, median | best | against btar | CPU seconds | memory, MB |
|---|---:|---:|---:|---:|---:|
| btar | 0.035 | 0.035 | 1.00× | 0.12 | 21 |
| v0.2.0 | 0.111 | 0.111 | 3.19× | 0.11 | 5 |
| busybox | 0.132 | 0.131 | 3.78× | 0.13 | 2 |
| GNU tar | 0.161 | 0.160 | 4.61× | 0.16 | 3 |
| bsdtar | 0.286 | 0.285 | 8.20× | 0.29 | 6 |

| create-gz | seconds, median | best | against btar | CPU seconds | memory, MB | size, MB |
|---|---:|---:|---:|---:|---:|---:|
| btar | 3.161 | 3.148 | 1.00× | 12.57 | 30 | 248.5 |
| v0.2.0 | 3.297 | 3.271 | 1.04× | 12.74 | 181 | 248.5 |
| GNU tar + pigz | 7.060 | 6.949 | 2.23× | 26.49 | 5 | 249.6 |
| GNU tar | 25.643 | 25.597 | 8.11× | 26.61 | 3 | 249.8 |
| busybox | 25.668 | 25.636 | 8.12× | 26.33 | 2 | 249.8 |
| bsdtar | 25.760 | 25.715 | 8.15× | 25.76 | 7 | 249.5 |
| vaar | failed |

| extract-gz | seconds, median | best | against btar | CPU seconds | memory, MB |
|---|---:|---:|---:|---:|---:|
| btar | 1.012 | 0.992 | 1.00× | 3.09 | 56 |
| v0.2.0 | 1.079 | 1.022 | 1.07× | 3.10 | 64 |
| GNU tar + pigz | 2.815 | 2.741 | 2.78× | 5.50 | 3 |
| bsdtar | 4.761 | 4.668 | 4.71× | 4.56 | 8 |
| GNU tar | 5.749 | 5.730 | 5.68× | 7.62 | 3 |
| busybox (result differs) | 7.538 | 7.473 | 7.45× | 11.05 | 2 |
| vaar | failed |

| create-zst | seconds, median | best | against btar | CPU seconds | memory, MB | size, MB |
|---|---:|---:|---:|---:|---:|---:|
| btar | 1.170 | 1.155 | 1.00× | 4.59 | 158 | 224.7 |
| rargz (result differs) | 1.383 | 1.379 | 1.18× | 5.27 | 34 | 235.6 |
| v0.2.0 | 1.504 | 1.468 | 1.29× | 5.69 | 221 | 224.3 |
| bsdtar | 1.778 | 1.762 | 1.52× | 5.80 | 80 | 223.7 |
| GNU tar + zstd -T0 | 1.897 | 1.868 | 1.62× | 6.33 | 76 | 223.6 |
| GNU tar | 4.635 | 4.390 | 3.96× | 6.24 | 39 | 223.6 |

| extract-zst | seconds, median | best | against btar | CPU seconds | memory, MB |
|---|---:|---:|---:|---:|---:|
| v0.2.0 | 1.105 | 1.073 | 0.94× | 3.27 | 44 |
| btar | 1.170 | 1.088 | 1.00× | 3.28 | 38 |
| GNU tar | 2.341 | 2.282 | 2.00× | 3.80 | 7 |
| rargz (result differs) | 3.867 | 3.772 | 3.31× | 3.73 | 6 |
| bsdtar | 4.088 | 3.980 | 3.49× | 3.88 | 10 |

## kernel on x86_64, AMD EPYC 9V74 80-Core Processor

4 CPUs; tar (GNU tar) 1.35, bsdtar 3.7.2 - libarchive 3.7.2 zlib/1.3 liblzma/5.4.5 bz2lib/1.0.8 liblz4/1.9.4 libzstd/1.5.5  

#### kernel: 86,668 files, 1,477 MB

| create | seconds, median | best | against btar | CPU seconds | memory, MB |
|---|---:|---:|---:|---:|---:|
| btar | 0.372 | 0.364 | 1.00× | 1.22 | 154 |
| v0.2.0 | 0.396 | 0.385 | 1.07× | 1.20 | 156 |
| busybox | 1.560 | 1.539 | 4.20× | 1.56 | 3 |
| GNU tar | 1.673 | 1.668 | 4.50× | 1.67 | 3 |
| uutils tar | 2.038 | 2.026 | 5.48× | 2.04 | 3 |
| vaar | 2.205 | 2.189 | 5.93× | 3.48 | 192 |
| bsdtar | 2.372 | 2.368 | 6.38× | 2.37 | 7 |

| extract | seconds, median | best | against btar | CPU seconds | memory, MB |
|---|---:|---:|---:|---:|---:|
| btar | 1.136 | 1.038 | 1.00× | 3.45 | 28 |
| v0.2.0 | 1.167 | 1.030 | 1.03× | 3.53 | 276 |
| puntar (result differs) | 1.713 | 1.679 | 1.51× | 5.21 | 10 |
| GNU tar | 3.001 | 2.987 | 2.64× | 2.85 | 3 |
| bsdtar | 4.355 | 4.246 | 3.83× | 4.12 | 8 |
| busybox (result differs) | 5.707 | 5.661 | 5.02× | 5.53 | 3 |
| uutils tar | failed |
| vaar | failed |

| list | seconds, median | best | against btar | CPU seconds | memory, MB |
|---|---:|---:|---:|---:|---:|
| btar | 0.039 | 0.039 | 1.00× | 0.13 | 19 |
| v0.2.0 | 0.090 | 0.089 | 2.28× | 0.09 | 6 |
| busybox | 0.159 | 0.158 | 4.04× | 0.16 | 2 |
| GNU tar | 0.174 | 0.173 | 4.42× | 0.17 | 3 |
| uutils tar | 0.230 | 0.229 | 5.85× | 0.23 | 3 |
| bsdtar | 0.275 | 0.274 | 6.99× | 0.27 | 7 |

| create-gz | seconds, median | best | against btar | CPU seconds | memory, MB | size, MB |
|---|---:|---:|---:|---:|---:|---:|
| btar | 4.911 | 4.889 | 1.00× | 19.54 | 34 | 248.5 |
| v0.2.0 | 5.040 | 5.009 | 1.03× | 19.65 | 183 | 248.5 |
| GNU tar + pigz | 9.927 | 9.892 | 2.02× | 38.67 | 5 | 249.6 |
| bsdtar | 29.951 | 29.874 | 6.10× | 29.95 | 7 | 249.5 |
| GNU tar | 31.216 | 31.041 | 6.36× | 32.62 | 3 | 249.8 |
| busybox | 31.262 | 31.212 | 6.37× | 32.38 | 3 | 249.8 |
| vaar | failed |

| extract-gz | seconds, median | best | against btar | CPU seconds | memory, MB |
|---|---:|---:|---:|---:|---:|
| btar | 1.558 | 1.473 | 1.00× | 5.07 | 58 |
| v0.2.0 | 1.612 | 1.482 | 1.03× | 5.06 | 65 |
| GNU tar + pigz | 4.102 | 4.046 | 2.63× | 8.25 | 3 |
| GNU tar | 6.549 | 6.389 | 4.20× | 9.24 | 3 |
| bsdtar | 6.617 | 6.425 | 4.25× | 6.37 | 8 |
| busybox (result differs) | 9.564 | 9.380 | 6.14× | 14.01 | 3 |
| vaar | failed |

| create-zst | seconds, median | best | against btar | CPU seconds | memory, MB | size, MB |
|---|---:|---:|---:|---:|---:|---:|
| btar | 1.677 | 1.647 | 1.00× | 6.59 | 151 | 224.7 |
| rargz (result differs) | 1.935 | 1.913 | 1.15× | 6.73 | 34 | 235.5 |
| v0.2.0 | 2.118 | 2.037 | 1.26× | 8.05 | 226 | 224.3 |
| bsdtar | 2.347 | 2.305 | 1.40× | 6.79 | 80 | 223.6 |
| GNU tar + zstd -T0 | 2.407 | 2.383 | 1.44× | 6.89 | 53 | 223.6 |
| GNU tar | 3.895 | 3.721 | 2.32× | 6.04 | 40 | 223.6 |

| extract-zst | seconds, median | best | against btar | CPU seconds | memory, MB |
|---|---:|---:|---:|---:|---:|
| v0.2.0 | 1.607 | 1.581 | 0.96× | 5.23 | 40 |
| btar | 1.673 | 1.525 | 1.00× | 5.23 | 38 |
| GNU tar | 3.624 | 3.513 | 2.17× | 5.58 | 8 |
| rargz (result differs) | 5.100 | 4.994 | 3.05× | 4.90 | 7 |
| bsdtar | 5.288 | 5.174 | 3.16× | 5.05 | 11 |

## node on aarch64, Neoverse-N2

4 CPUs; tar (GNU tar) 1.35, bsdtar 3.7.2 - libarchive 3.7.2 zlib/1.3 liblzma/5.4.5 bz2lib/1.0.8 liblz4/1.9.4 libzstd/1.5.5  

#### node: 91,643 files, 688 MB

| create | seconds, median | best | against btar | CPU seconds | memory, MB |
|---|---:|---:|---:|---:|---:|
| btar | 0.250 | 0.245 | 1.00× | 0.73 | 157 |
| v0.2.0 | 0.258 | 0.253 | 1.03× | 0.70 | 149 |
| GNU tar | 0.786 | 0.780 | 3.14× | 0.79 | 4 |
| busybox | 0.824 | 0.821 | 3.29× | 0.82 | 2 |
| vaar | 1.270 | 1.257 | 5.07× | 2.01 | 193 |
| bsdtar | 1.395 | 1.386 | 5.57× | 1.39 | 7 |

| extract | seconds, median | best | against btar | CPU seconds | memory, MB |
|---|---:|---:|---:|---:|---:|
| btar | 0.946 | 0.916 | 1.00× | 3.07 | 29 |
| v0.2.0 | 0.965 | 0.948 | 1.02× | 3.10 | 215 |
| puntar (result differs) | 1.319 | 1.255 | 1.39× | 3.70 | 10 |
| GNU tar | 1.699 | 1.686 | 1.80× | 1.56 | 3 |
| bsdtar | 2.630 | 2.608 | 2.78× | 2.48 | 8 |
| busybox (result differs) | 3.651 | 3.578 | 3.86× | 3.50 | 2 |
| vaar | failed |

| list | seconds, median | best | against btar | CPU seconds | memory, MB |
|---|---:|---:|---:|---:|---:|
| btar | 0.035 | 0.035 | 1.00× | 0.08 | 37 |
| v0.2.0 | 0.068 | 0.067 | 1.93× | 0.07 | 5 |
| GNU tar | 0.117 | 0.117 | 3.32× | 0.12 | 3 |
| busybox | 0.130 | 0.129 | 3.69× | 0.13 | 2 |
| bsdtar | 0.247 | 0.246 | 6.98× | 0.25 | 6 |

| create-gz | seconds, median | best | against btar | CPU seconds | memory, MB | size, MB |
|---|---:|---:|---:|---:|---:|---:|
| btar | 1.985 | 1.979 | 1.00× | 7.85 | 79 | 180.8 |
| v0.2.0 | 2.076 | 2.060 | 1.05× | 7.93 | 189 | 180.8 |
| GNU tar + pigz | 5.024 | 4.947 | 2.53× | 18.27 | 5 | 181.3 |
| GNU tar | 18.030 | 18.016 | 9.08× | 18.72 | 4 | 181.5 |
| busybox | 18.091 | 18.062 | 9.12× | 18.70 | 2 | 181.5 |
| bsdtar | 18.230 | 18.181 | 9.19× | 18.23 | 7 | 181.1 |
| vaar | failed |

| extract-gz | seconds, median | best | against btar | CPU seconds | memory, MB |
|---|---:|---:|---:|---:|---:|
| v0.2.0 | 1.179 | 1.172 | 0.99× | 3.81 | 61 |
| btar | 1.186 | 1.178 | 1.00× | 3.82 | 57 |
| GNU tar + pigz | 2.626 | 2.561 | 2.21× | 3.83 | 3 |
| GNU tar | 3.974 | 3.968 | 3.35× | 4.91 | 3 |
| bsdtar | 3.978 | 3.908 | 3.35× | 3.77 | 8 |
| busybox (result differs) | 6.650 | 6.592 | 5.61× | 7.85 | 2 |
| vaar | failed |

| create-zst | seconds, median | best | against btar | CPU seconds | memory, MB | size, MB |
|---|---:|---:|---:|---:|---:|---:|
| btar | 0.769 | 0.759 | 1.00× | 2.98 | 141 | 163.5 |
| v0.2.0 | 1.069 | 1.058 | 1.39× | 4.02 | 225 | 163.0 |
| rargz (result differs) | 1.244 | 1.229 | 1.62× | 3.73 | 37 | 173.1 |
| GNU tar + zstd -T0 | 1.302 | 1.291 | 1.69× | 4.06 | 82 | 161.0 |
| bsdtar | 1.719 | 1.714 | 2.24× | 4.12 | 87 | 161.2 |
| GNU tar | 3.072 | 2.929 | 4.00× | 3.98 | 45 | 161.0 |

| extract-zst | seconds, median | best | against btar | CPU seconds | memory, MB |
|---|---:|---:|---:|---:|---:|
| v0.2.0 | 1.198 | 1.190 | 0.99× | 3.80 | 47 |
| btar | 1.206 | 1.188 | 1.00× | 3.82 | 40 |
| GNU tar | 1.955 | 1.949 | 1.62× | 2.63 | 7 |
| rargz (result differs) | 3.079 | 3.005 | 2.55× | 2.94 | 6 |
| bsdtar | 3.282 | 3.204 | 2.72× | 3.13 | 10 |

## node on x86_64, Intel(R) Xeon(R) 6975P-C

4 CPUs; tar (GNU tar) 1.35, bsdtar 3.7.2 - libarchive 3.7.2 zlib/1.3 liblzma/5.4.5 bz2lib/1.0.8 liblz4/1.9.4 libzstd/1.5.5  

#### node: 91,643 files, 688 MB

| create | seconds, median | best | against btar | CPU seconds | memory, MB |
|---|---:|---:|---:|---:|---:|
| btar | 0.265 | 0.262 | 1.00× | 0.83 | 185 |
| v0.2.0 | 0.272 | 0.267 | 1.03× | 0.82 | 181 |
| GNU tar | 0.603 | 0.595 | 2.28× | 0.60 | 4 |
| busybox | 0.666 | 0.660 | 2.52× | 0.67 | 3 |
| uutils tar | 0.747 | 0.733 | 2.82× | 0.75 | 8 |
| bsdtar | 0.992 | 0.980 | 3.75× | 0.99 | 7 |
| vaar | 1.128 | 1.112 | 4.26× | 1.85 | 181 |

| extract | seconds, median | best | against btar | CPU seconds | memory, MB |
|---|---:|---:|---:|---:|---:|
| btar | 0.814 | 0.788 | 1.00× | 2.97 | 31 |
| v0.2.0 | 0.848 | 0.836 | 1.04× | 3.07 | 225 |
| puntar (result differs) | 1.030 | 1.017 | 1.27× | 3.32 | 11 |
| GNU tar | 1.210 | 1.202 | 1.49× | 1.18 | 3 |
| bsdtar | 1.756 | 1.736 | 2.16× | 1.72 | 8 |
| busybox (result differs) | 2.473 | 2.454 | 3.04× | 2.44 | 3 |
| uutils tar | failed |
| vaar | failed |

| list | seconds, median | best | against btar | CPU seconds | memory, MB |
|---|---:|---:|---:|---:|---:|
| btar | 0.039 | 0.038 | 1.00× | 0.10 | 46 |
| v0.2.0 | 0.058 | 0.057 | 1.48× | 0.06 | 6 |
| busybox | 0.089 | 0.088 | 2.28× | 0.09 | 2 |
| GNU tar | 0.095 | 0.095 | 2.42× | 0.09 | 3 |
| uutils tar | 0.136 | 0.134 | 3.48× | 0.14 | 3 |
| bsdtar | 0.199 | 0.199 | 5.09× | 0.20 | 7 |

| create-gz | seconds, median | best | against btar | CPU seconds | memory, MB | size, MB |
|---|---:|---:|---:|---:|---:|---:|
| btar | 2.746 | 2.740 | 1.00× | 10.90 | 95 | 180.8 |
| v0.2.0 | 2.830 | 2.823 | 1.03× | 10.91 | 213 | 180.8 |
| GNU tar + pigz | 6.107 | 6.054 | 2.22× | 23.33 | 6 | 181.3 |
| bsdtar | 17.971 | 17.962 | 6.54× | 17.97 | 8 | 181.1 |
| GNU tar | 20.068 | 20.038 | 7.31× | 20.76 | 4 | 181.5 |
| busybox | 20.105 | 20.094 | 7.32× | 20.71 | 3 | 181.5 |
| vaar | failed |

| extract-gz | seconds, median | best | against btar | CPU seconds | memory, MB |
|---|---:|---:|---:|---:|---:|
| btar | 1.074 | 1.063 | 1.00× | 3.90 | 62 |
| v0.2.0 | 1.076 | 1.065 | 1.00× | 3.88 | 62 |
| GNU tar + pigz | 2.691 | 2.671 | 2.51× | 4.15 | 3 |
| bsdtar | 3.419 | 3.404 | 3.18× | 3.39 | 8 |
| GNU tar | 3.938 | 3.927 | 3.67× | 4.92 | 3 |
| busybox (result differs) | 5.556 | 5.516 | 5.17× | 6.92 | 3 |
| vaar | failed |

| create-zst | seconds, median | best | against btar | CPU seconds | memory, MB | size, MB |
|---|---:|---:|---:|---:|---:|---:|
| btar | 0.921 | 0.905 | 1.00× | 3.61 | 142 | 163.3 |
| v0.2.0 | 1.209 | 1.194 | 1.31× | 4.65 | 259 | 162.8 |
| rargz (result differs) | 1.216 | 1.199 | 1.32× | 3.94 | 38 | 173.2 |
| GNU tar + zstd -T0 | 1.332 | 1.297 | 1.45× | 3.31 | 58 | 160.6 |
| bsdtar | 1.436 | 1.428 | 1.56× | 3.93 | 87 | 161.5 |
| GNU tar | 2.191 | 2.088 | 2.38× | 3.01 | 45 | 160.6 |

| extract-zst | seconds, median | best | against btar | CPU seconds | memory, MB |
|---|---:|---:|---:|---:|---:|
| btar | 1.045 | 1.039 | 1.00× | 3.64 | 41 |
| v0.2.0 | 1.052 | 1.038 | 1.01× | 3.66 | 63 |
| GNU tar | 1.471 | 1.421 | 1.41× | 2.24 | 8 |
| rargz (result differs) | 2.106 | 2.099 | 2.02× | 2.09 | 7 |
| bsdtar | 2.222 | 2.202 | 2.13× | 2.21 | 11 |

## small on aarch64, Neoverse-N2

4 CPUs; tar (GNU tar) 1.35, bsdtar 3.7.2 - libarchive 3.7.2 zlib/1.3 liblzma/5.4.5 bz2lib/1.0.8 liblz4/1.9.4 libzstd/1.5.5  

#### small: 1,054 files, 1 MB

| create | seconds, median | best | against btar | CPU seconds | memory, MB |
|---|---:|---:|---:|---:|---:|
| btar | 0.00468 | 0.00453 | 1.00× | 0.01 | 6 |
| v0.2.0 | 0.00506 | 0.00459 | 1.08× | 0.01 | 7 |
| GNU tar | 0.00662 | 0.00655 | 1.41× | 0.01 | 3 |
| busybox | 0.00779 | 0.00739 | 1.66× | 0.01 | 2 |
| bsdtar | 0.01471 | 0.01437 | 3.14× | 0.01 | 7 |
| vaar | 0.01983 | 0.01432 | 4.23× | 0.02 | 12 |

| extract | seconds, median | best | against btar | CPU seconds | memory, MB |
|---|---:|---:|---:|---:|---:|
| btar | 0.01380 | 0.01371 | 1.00× | 0.02 | 6 |
| puntar (result differs) | 0.01532 | 0.01497 | 1.11× | 0.05 | 4 |
| GNU tar | 0.01672 | 0.01663 | 1.21× | 0.02 | 3 |
| v0.2.0 | 0.01774 | 0.01737 | 1.28× | 0.02 | 6 |
| bsdtar | 0.02533 | 0.02512 | 1.84× | 0.03 | 6 |
| busybox (result differs) | 0.03601 | 0.03568 | 2.61× | 0.04 | 2 |
| vaar | failed |

| list | seconds, median | best | against btar | CPU seconds | memory, MB |
|---|---:|---:|---:|---:|---:|
| btar | 0.00187 | 0.00177 | 1.00× | 0.00 | 5 |
| v0.2.0 | 0.00228 | 0.00215 | 1.22× | 0.00 | 5 |
| busybox | 0.00231 | 0.00225 | 1.24× | 0.00 | 2 |
| GNU tar | 0.00240 | 0.00236 | 1.29× | 0.00 | 3 |
| bsdtar | 0.00435 | 0.00421 | 2.33× | 0.00 | 6 |

| create-gz | seconds, median | best | against btar | CPU seconds | memory, MB | size, MB |
|---|---:|---:|---:|---:|---:|---:|
| btar | 0.01370 | 0.01344 | 1.00× | 0.03 | 11 | 0.3 |
| v0.2.0 | 0.01394 | 0.01315 | 1.02× | 0.03 | 12 | 0.3 |
| GNU tar + pigz | 0.01907 | 0.01661 | 1.39× | 0.05 | 3 | 0.3 |
| busybox | 0.03734 | 0.03720 | 2.72× | 0.04 | 2 | 0.3 |
| GNU tar | 0.03765 | 0.03723 | 2.75× | 0.04 | 3 | 0.3 |
| bsdtar | 0.04912 | 0.04898 | 3.58× | 0.05 | 7 | 0.3 |
| vaar | failed |

| extract-gz | seconds, median | best | against btar | CPU seconds | memory, MB |
|---|---:|---:|---:|---:|---:|
| btar | 0.01608 | 0.01590 | 1.00× | 0.02 | 8 |
| GNU tar + pigz | 0.01865 | 0.01826 | 1.16× | 0.02 | 3 |
| v0.2.0 | 0.01876 | 0.01865 | 1.17× | 0.02 | 8 |
| GNU tar | 0.01971 | 0.01943 | 1.23× | 0.03 | 3 |
| bsdtar | 0.02764 | 0.02740 | 1.72× | 0.03 | 7 |
| busybox (result differs) | 0.03981 | 0.03976 | 2.48× | 0.05 | 2 |
| vaar | failed |

| create-zst | seconds, median | best | against btar | CPU seconds | memory, MB | size, MB |
|---|---:|---:|---:|---:|---:|---:|
| btar | 0.00833 | 0.00805 | 1.00× | 0.02 | 12 | 0.3 |
| v0.2.0 | 0.00863 | 0.00810 | 1.04× | 0.02 | 14 | 0.3 |
| rargz (result differs) | 0.01256 | 0.01247 | 1.51× | 0.02 | 7 | 0.3 |
| GNU tar | 0.01400 | 0.01384 | 1.68× | 0.02 | 6 | 0.3 |
| GNU tar + zstd -T0 | 0.01409 | 0.01391 | 1.69× | 0.02 | 6 | 0.3 |
| bsdtar | 0.02121 | 0.02096 | 2.55× | 0.02 | 10 | 0.3 |

| extract-zst | seconds, median | best | against btar | CPU seconds | memory, MB |
|---|---:|---:|---:|---:|---:|
| btar | 0.01647 | 0.01606 | 1.00× | 0.02 | 11 |
| GNU tar | 0.01837 | 0.01821 | 1.12× | 0.02 | 6 |
| v0.2.0 | 0.01966 | 0.01937 | 1.19× | 0.02 | 11 |
| rargz (result differs) | 0.02505 | 0.02478 | 1.52× | 0.02 | 5 |
| bsdtar | 0.02730 | 0.02703 | 1.66× | 0.03 | 9 |

## small on x86_64, AMD EPYC 7763 64-Core Processor

4 CPUs; tar (GNU tar) 1.35, bsdtar 3.7.2 - libarchive 3.7.2 zlib/1.3 liblzma/5.4.5 bz2lib/1.0.8 liblz4/1.9.4 libzstd/1.5.5  

#### small: 1,054 files, 1 MB

| create | seconds, median | best | against btar | CPU seconds | memory, MB |
|---|---:|---:|---:|---:|---:|
| v0.2.0 | 0.00719 | 0.00681 | 0.99× | 0.02 | 7 |
| btar | 0.00728 | 0.00706 | 1.00× | 0.02 | 7 |
| GNU tar | 0.01082 | 0.01072 | 1.49× | 0.01 | 3 |
| busybox | 0.01320 | 0.01290 | 1.81× | 0.01 | 2 |
| uutils tar | 0.01355 | 0.01311 | 1.86× | 0.01 | 3 |
| bsdtar | 0.02228 | 0.02189 | 3.06× | 0.02 | 7 |
| vaar | 0.02234 | 0.02152 | 3.07× | 0.03 | 13 |

| extract | seconds, median | best | against btar | CPU seconds | memory, MB |
|---|---:|---:|---:|---:|---:|
| btar | 0.02500 | 0.02493 | 1.00× | 0.04 | 6 |
| puntar (result differs) | 0.03372 | 0.03299 | 1.35× | 0.12 | 5 |
| GNU tar | 0.03687 | 0.03649 | 1.47× | 0.04 | 3 |
| v0.2.0 | 0.03724 | 0.03668 | 1.49× | 0.04 | 6 |
| bsdtar | 0.05167 | 0.05114 | 2.07× | 0.05 | 7 |
| busybox (result differs) | 0.07390 | 0.07269 | 2.96× | 0.07 | 3 |
| uutils tar | failed |
| vaar | failed |

| list | seconds, median | best | against btar | CPU seconds | memory, MB |
|---|---:|---:|---:|---:|---:|
| btar | 0.00206 | 0.00196 | 1.00× | 0.00 | 6 |
| uutils tar | 0.00233 | 0.00228 | 1.13× | 0.00 | 3 |
| v0.2.0 | 0.00257 | 0.00251 | 1.25× | 0.00 | 6 |
| busybox | 0.00282 | 0.00276 | 1.37× | 0.00 | 2 |
| GNU tar | 0.00283 | 0.00274 | 1.37× | 0.00 | 3 |
| bsdtar | 0.00531 | 0.00505 | 2.58× | 0.01 | 7 |

| create-gz | seconds, median | best | against btar | CPU seconds | memory, MB | size, MB |
|---|---:|---:|---:|---:|---:|---:|
| v0.2.0 | 0.01873 | 0.01798 | 0.96× | 0.04 | 12 | 0.3 |
| btar | 0.01959 | 0.01776 | 1.00× | 0.04 | 12 | 0.3 |
| GNU tar + pigz | 0.02594 | 0.02446 | 1.32× | 0.07 | 5 | 0.3 |
| busybox | 0.04944 | 0.04887 | 2.52× | 0.06 | 2 | 0.3 |
| GNU tar | 0.05000 | 0.04983 | 2.55× | 0.06 | 3 | 0.3 |
| bsdtar | 0.06690 | 0.06643 | 3.41× | 0.07 | 7 | 0.3 |
| vaar | failed |

| extract-gz | seconds, median | best | against btar | CPU seconds | memory, MB |
|---|---:|---:|---:|---:|---:|
| btar | 0.03275 | 0.03247 | 1.00× | 0.04 | 9 |
| v0.2.0 | 0.03991 | 0.03953 | 1.22× | 0.04 | 8 |
| GNU tar | 0.04144 | 0.04066 | 1.27× | 0.05 | 3 |
| GNU tar + pigz | 0.04303 | 0.04209 | 1.31× | 0.05 | 3 |
| bsdtar | 0.05606 | 0.05582 | 1.71× | 0.06 | 7 |
| busybox (result differs) | 0.08158 | 0.08007 | 2.49× | 0.09 | 2 |
| vaar | failed |

| create-zst | seconds, median | best | against btar | CPU seconds | memory, MB | size, MB |
|---|---:|---:|---:|---:|---:|---:|
| btar | 0.01183 | 0.01111 | 1.00× | 0.03 | 13 | 0.3 |
| v0.2.0 | 0.01236 | 0.01187 | 1.04× | 0.03 | 14 | 0.3 |
| rargz (result differs) | 0.01839 | 0.01786 | 1.55× | 0.03 | 8 | 0.3 |
| GNU tar + zstd -T0 | 0.01984 | 0.01919 | 1.68× | 0.02 | 6 | 0.3 |
| GNU tar | 0.01987 | 0.01909 | 1.68× | 0.02 | 6 | 0.3 |
| bsdtar | 0.03135 | 0.03096 | 2.65× | 0.03 | 10 | 0.3 |

| extract-zst | seconds, median | best | against btar | CPU seconds | memory, MB |
|---|---:|---:|---:|---:|---:|
| btar | 0.03441 | 0.03418 | 1.00× | 0.05 | 12 |
| v0.2.0 | 0.04156 | 0.04039 | 1.21× | 0.05 | 11 |
| GNU tar | 0.04207 | 0.04161 | 1.22× | 0.05 | 6 |
| rargz (result differs) | 0.05516 | 0.05449 | 1.60× | 0.05 | 6 |
| bsdtar | 0.05537 | 0.05490 | 1.61× | 0.05 | 9 |
