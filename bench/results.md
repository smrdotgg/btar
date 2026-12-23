# Benchmark results

From [run 51298074111](https://github.com/smrdotgg/btar/actions/runs/51298074111) of the Bench workflow on 2026-12-23, at commit 143c167.

Tools take turns within each round. What they write stays in memory meanwhile, so that this times
programs and not disks. "result differs" means that an archive lists differently from GNU tar's, or that
an extracted tree isn't the same as the original in names, modes, times, links and contents.

## big on aarch64, Neoverse-N2

4 CPUs; tar (GNU tar) 1.35, bsdtar 3.7.2 - libarchive 3.7.2 zlib/1.3 liblzma/5.4.5 bz2lib/1.0.8 liblz4/1.9.4 libzstd/1.5.5  

#### big: 4 files, 2,694 MB

| create | seconds, median | best | against btar | CPU seconds | memory, MB |
|---|---:|---:|---:|---:|---:|
| btar | 0.659 | 0.653 | 1.00× | 0.66 | 5 |
| busybox | 0.768 | 0.760 | 1.17× | 0.77 | 2 |
| vaar | 1.114 | 1.103 | 1.69× | 1.14 | 5 |
| bsdtar | 1.255 | 1.247 | 1.91× | 1.25 | 7 |
| GNU tar | 1.378 | 1.366 | 2.09× | 1.38 | 3 |

| extract | seconds, median | best | against btar | CPU seconds | memory, MB |
|---|---:|---:|---:|---:|---:|
| btar | 0.359 | 0.357 | 1.00× | 1.39 | 9 |
| puntar (result differs) | 0.414 | 0.412 | 1.15× | 0.75 | 4 |
| busybox (result differs) | 0.757 | 0.744 | 2.11× | 0.76 | 2 |
| bsdtar | 0.892 | 0.879 | 2.48× | 0.89 | 6 |
| GNU tar | 1.428 | 1.411 | 3.98× | 1.42 | 3 |
| vaar | failed |

| list | seconds, median | best | against btar | CPU seconds | memory, MB |
|---|---:|---:|---:|---:|---:|
| busybox | 0.001 | 0.001 | 0.72× | 0.00 | 2 |
| btar | 0.001 | 0.001 | 1.00× | 0.00 | 4 |
| GNU tar | 0.001 | 0.001 | 1.04× | 0.00 | 3 |
| bsdtar | 0.003 | 0.003 | 2.02× | 0.00 | 6 |

| create-gz | seconds, median | best | against btar | CPU seconds | memory, MB | size, MB |
|---|---:|---:|---:|---:|---:|---:|
| btar | 6.235 | 6.176 | 1.00× | 23.86 | 29 | 775.5 |
| GNU tar + pigz | 11.706 | 11.596 | 1.88× | 44.15 | 5 | 777.4 |
| bsdtar | 41.637 | 41.637 | 6.68× | 41.64 | 7 | 777.5 |
| busybox | 44.432 | 44.432 | 7.13× | 44.62 | 2 | 777.7 |
| GNU tar | 44.499 | 44.499 | 7.14× | 45.44 | 3 | 777.7 |
| vaar | failed |

| extract-gz | seconds, median | best | against btar | CPU seconds | memory, MB |
|---|---:|---:|---:|---:|---:|
| btar | 1.474 | 1.469 | 1.00× | 3.82 | 121 |
| bsdtar | 3.335 | 3.327 | 2.26× | 3.33 | 7 |
| GNU tar + pigz | 3.574 | 3.565 | 2.42× | 6.98 | 3 |
| GNU tar | 9.690 | 9.685 | 6.57× | 11.31 | 3 |
| busybox (result differs) | 12.641 | 12.622 | 8.57× | 13.87 | 2 |
| vaar | failed |

| create-zst | seconds, median | best | against btar | CPU seconds | memory, MB | size, MB |
|---|---:|---:|---:|---:|---:|---:|
| rargz (result differs) | 1.593 | 1.572 | 0.81× | 6.19 | 81 | 752.8 |
| bsdtar | 1.878 | 1.865 | 0.96× | 6.37 | 110 | 737.0 |
| btar | 1.960 | 1.925 | 1.00× | 7.17 | 97 | 737.3 |
| GNU tar + zstd -T0 | 2.550 | 2.516 | 1.30× | 8.17 | 109 | 736.4 |
| GNU tar | 6.145 | 5.989 | 3.13× | 8.02 | 54 | 736.4 |

| extract-zst | seconds, median | best | against btar | CPU seconds | memory, MB |
|---|---:|---:|---:|---:|---:|
| btar | 1.147 | 1.124 | 1.00× | 2.60 | 24 |
| bsdtar | 2.142 | 2.135 | 1.87× | 2.14 | 9 |
| GNU tar | 2.212 | 2.200 | 1.93× | 4.37 | 7 |
| rargz (result differs) | 2.811 | 2.792 | 2.45× | 2.81 | 6 |

## big on x86_64, AMD EPYC 7763 64-Core Processor

4 CPUs; tar (GNU tar) 1.35, bsdtar 3.7.2 - libarchive 3.7.2 zlib/1.3 liblzma/5.4.5 bz2lib/1.0.8 liblz4/1.9.4 libzstd/1.5.5  

#### big: 4 files, 2,694 MB

| create | seconds, median | best | against btar | CPU seconds | memory, MB |
|---|---:|---:|---:|---:|---:|
| busybox | 1.176 | 1.174 | 0.74× | 1.18 | 2 |
| btar | 1.585 | 1.583 | 1.00× | 1.58 | 5 |
| vaar | 1.604 | 1.596 | 1.01× | 1.67 | 6 |
| bsdtar | 2.044 | 2.010 | 1.29× | 2.04 | 7 |
| GNU tar | 2.169 | 2.166 | 1.37× | 2.17 | 3 |
| uutils tar (result differs) | 2.523 | 2.498 | 1.59× | 2.52 | 3 |

| extract | seconds, median | best | against btar | CPU seconds | memory, MB |
|---|---:|---:|---:|---:|---:|
| btar | 0.492 | 0.488 | 1.00× | 1.83 | 10 |
| puntar (result differs) | 0.571 | 0.561 | 1.16× | 1.05 | 4 |
| busybox (result differs) | 1.166 | 1.162 | 2.37× | 1.17 | 2 |
| bsdtar | 1.262 | 1.255 | 2.57× | 1.26 | 7 |
| GNU tar | 2.285 | 2.272 | 4.65× | 2.28 | 3 |
| uutils tar | failed |
| vaar | failed |

| list | seconds, median | best | against btar | CPU seconds | memory, MB |
|---|---:|---:|---:|---:|---:|
| busybox | 0.001 | 0.001 | 0.54× | 0.00 | 2 |
| GNU tar | 0.002 | 0.002 | 0.89× | 0.00 | 3 |
| btar | 0.002 | 0.002 | 1.00× | 0.00 | 4 |
| bsdtar | 0.003 | 0.003 | 1.80× | 0.00 | 7 |
| uutils tar | 0.227 | 0.226 | 131.96× | 0.23 | 3 |

| create-gz | seconds, median | best | against btar | CPU seconds | memory, MB | size, MB |
|---|---:|---:|---:|---:|---:|---:|
| btar | 12.401 | 12.342 | 1.00× | 47.98 | 30 | 775.5 |
| GNU tar + pigz | 19.403 | 19.368 | 1.56× | 76.90 | 6 | 777.4 |
| bsdtar | 55.051 | 55.051 | 4.44× | 55.05 | 7 | 777.5 |
| busybox | 58.490 | 58.490 | 4.72× | 59.02 | 2 | 777.7 |
| GNU tar | 58.701 | 58.701 | 4.73× | 60.11 | 3 | 777.7 |
| vaar | failed |

| extract-gz | seconds, median | best | against btar | CPU seconds | memory, MB |
|---|---:|---:|---:|---:|---:|
| btar | 1.754 | 1.738 | 1.00× | 4.82 | 109 |
| bsdtar | 4.624 | 4.615 | 2.64× | 4.62 | 7 |
| GNU tar + pigz | 5.598 | 5.582 | 3.19× | 11.89 | 3 |
| GNU tar | 11.858 | 11.828 | 6.76× | 14.72 | 3 |
| busybox (result differs) | 15.744 | 15.582 | 8.98× | 17.89 | 2 |
| vaar | failed |

| create-zst | seconds, median | best | against btar | CPU seconds | memory, MB | size, MB |
|---|---:|---:|---:|---:|---:|---:|
| bsdtar | 2.695 | 2.688 | 0.89× | 9.26 | 120 | 737.0 |
| btar | 3.030 | 2.999 | 1.00× | 11.26 | 97 | 737.5 |
| GNU tar + zstd -T0 | 4.363 | 4.328 | 1.44× | 12.07 | 72 | 736.4 |
| GNU tar | 6.871 | 6.624 | 2.27× | 10.67 | 54 | 736.4 |
| rargz | failed |

| extract-zst | seconds, median | best | against btar | CPU seconds | memory, MB |
|---|---:|---:|---:|---:|---:|
| btar | 1.508 | 1.480 | 1.00× | 4.26 | 21 |
| bsdtar | 2.573 | 2.551 | 1.71× | 2.57 | 9 |
| GNU tar | 3.628 | 3.455 | 2.41× | 7.21 | 7 |
| rargz | failed |

## kernel on aarch64, Neoverse-N2

4 CPUs; tar (GNU tar) 1.35, bsdtar 3.7.2 - libarchive 3.7.2 zlib/1.3 liblzma/5.4.5 bz2lib/1.0.8 liblz4/1.9.4 libzstd/1.5.5  

#### kernel: 86,668 files, 1,477 MB

| create | seconds, median | best | against btar | CPU seconds | memory, MB |
|---|---:|---:|---:|---:|---:|
| btar | 0.407 | 0.392 | 1.00× | 1.04 | 161 |
| busybox | 1.153 | 1.142 | 2.83× | 1.15 | 2 |
| GNU tar | 1.241 | 1.224 | 3.05× | 1.24 | 3 |
| vaar | 1.624 | 1.615 | 3.99× | 2.36 | 193 |
| bsdtar | 1.841 | 1.822 | 4.53× | 1.84 | 7 |

| extract | seconds, median | best | against btar | CPU seconds | memory, MB |
|---|---:|---:|---:|---:|---:|
| btar | 0.773 | 0.730 | 1.00× | 2.30 | 275 |
| puntar (result differs) | 1.336 | 1.330 | 1.73× | 3.73 | 10 |
| GNU tar | 1.971 | 1.940 | 2.55× | 1.85 | 3 |
| bsdtar | 2.964 | 2.890 | 3.83× | 2.75 | 8 |
| busybox (result differs) | 3.716 | 3.673 | 4.81× | 3.61 | 2 |
| vaar | failed |

| list | seconds, median | best | against btar | CPU seconds | memory, MB |
|---|---:|---:|---:|---:|---:|
| btar | 0.107 | 0.104 | 1.00× | 0.11 | 5 |
| busybox | 0.133 | 0.132 | 1.24× | 0.13 | 2 |
| GNU tar | 0.162 | 0.160 | 1.52× | 0.16 | 3 |
| bsdtar | 0.291 | 0.284 | 2.72× | 0.29 | 6 |

| create-gz | seconds, median | best | against btar | CPU seconds | memory, MB | size, MB |
|---|---:|---:|---:|---:|---:|---:|
| btar | 3.339 | 3.307 | 1.00× | 12.85 | 186 | 248.5 |
| GNU tar + pigz | 7.114 | 7.055 | 2.13× | 26.54 | 5 | 249.6 |
| GNU tar | 25.710 | 25.675 | 7.70× | 26.79 | 3 | 249.8 |
| busybox | 25.730 | 25.710 | 7.70× | 26.43 | 2 | 249.8 |
| bsdtar | 25.919 | 25.901 | 7.76× | 25.91 | 7 | 249.5 |
| vaar | failed |

| extract-gz | seconds, median | best | against btar | CPU seconds | memory, MB |
|---|---:|---:|---:|---:|---:|
| btar | 1.030 | 1.003 | 1.00× | 3.25 | 65 |
| GNU tar + pigz | 2.823 | 2.799 | 2.74× | 5.54 | 3 |
| bsdtar | 4.787 | 4.736 | 4.65× | 4.60 | 8 |
| GNU tar | 5.811 | 5.749 | 5.64× | 7.66 | 3 |
| busybox (result differs) | 7.548 | 7.537 | 7.33× | 11.16 | 3 |
| vaar | failed |

| create-zst | seconds, median | best | against btar | CPU seconds | memory, MB | size, MB |
|---|---:|---:|---:|---:|---:|---:|
| rargz (result differs) | 1.407 | 1.397 | 0.91× | 5.29 | 34 | 235.6 |
| btar | 1.543 | 1.483 | 1.00× | 5.74 | 223 | 224.3 |
| bsdtar | 1.783 | 1.765 | 1.16× | 5.78 | 82 | 223.7 |
| GNU tar + zstd -T0 | 1.902 | 1.868 | 1.23× | 6.32 | 76 | 223.6 |
| GNU tar | 4.596 | 4.438 | 2.98× | 6.21 | 39 | 223.6 |

| extract-zst | seconds, median | best | against btar | CPU seconds | memory, MB |
|---|---:|---:|---:|---:|---:|
| btar | 1.093 | 1.080 | 1.00× | 3.29 | 38 |
| GNU tar | 2.371 | 2.341 | 2.17× | 3.83 | 7 |
| rargz (result differs) | 3.819 | 3.796 | 3.50× | 3.74 | 6 |
| bsdtar | 4.036 | 3.992 | 3.69× | 3.86 | 10 |

## kernel on x86_64, INTEL(R) XEON(R) PLATINUM 8573C

4 CPUs; tar (GNU tar) 1.35, bsdtar 3.7.2 - libarchive 3.7.2 zlib/1.3 liblzma/5.4.5 bz2lib/1.0.8 liblz4/1.9.4 libzstd/1.5.5  

#### kernel: 86,668 files, 1,477 MB

| create | seconds, median | best | against btar | CPU seconds | memory, MB |
|---|---:|---:|---:|---:|---:|
| btar | 0.515 | 0.513 | 1.00× | 1.35 | 163 |
| busybox | 1.144 | 1.131 | 2.22× | 1.14 | 3 |
| GNU tar | 1.178 | 1.166 | 2.29× | 1.18 | 3 |
| uutils tar | 1.400 | 1.385 | 2.72× | 1.40 | 3 |
| bsdtar | 1.654 | 1.647 | 3.21× | 1.65 | 7 |
| vaar | 1.910 | 1.881 | 3.71× | 3.01 | 184 |

| extract | seconds, median | best | against btar | CPU seconds | memory, MB |
|---|---:|---:|---:|---:|---:|
| btar | 1.019 | 0.978 | 1.00× | 3.05 | 281 |
| puntar (result differs) | 1.450 | 1.416 | 1.42× | 4.15 | 10 |
| GNU tar | 1.994 | 1.954 | 1.96× | 1.82 | 3 |
| bsdtar | 2.653 | 2.638 | 2.60× | 2.48 | 8 |
| busybox (result differs) | 3.565 | 3.510 | 3.50× | 3.38 | 3 |
| uutils tar | failed |
| vaar | failed |

| list | seconds, median | best | against btar | CPU seconds | memory, MB |
|---|---:|---:|---:|---:|---:|
| btar | 0.111 | 0.111 | 1.00× | 0.11 | 5 |
| busybox | 0.118 | 0.118 | 1.06× | 0.12 | 2 |
| GNU tar | 0.162 | 0.161 | 1.46× | 0.16 | 3 |
| uutils tar | 0.261 | 0.261 | 2.35× | 0.26 | 3 |
| bsdtar | 0.311 | 0.308 | 2.80× | 0.31 | 7 |

| create-gz | seconds, median | best | against btar | CPU seconds | memory, MB | size, MB |
|---|---:|---:|---:|---:|---:|---:|
| btar | 6.214 | 6.054 | 1.00× | 24.18 | 189 | 248.5 |
| GNU tar + pigz | 11.648 | 11.554 | 1.87× | 46.03 | 5 | 249.6 |
| bsdtar | 32.477 | 32.398 | 5.23× | 32.48 | 7 | 249.5 |
| GNU tar | 36.266 | 35.729 | 5.84× | 37.49 | 3 | 249.8 |
| busybox | 36.455 | 35.793 | 5.87× | 37.36 | 3 | 249.8 |
| vaar | failed |

| extract-gz | seconds, median | best | against btar | CPU seconds | memory, MB |
|---|---:|---:|---:|---:|---:|
| btar | 1.484 | 1.376 | 1.00× | 4.83 | 62 |
| GNU tar + pigz | 4.658 | 4.513 | 3.14× | 8.49 | 3 |
| bsdtar | 5.883 | 5.576 | 3.96× | 5.58 | 9 |
| GNU tar | 8.065 | 7.621 | 5.43× | 9.98 | 3 |
| busybox (result differs) | 9.474 | 8.877 | 6.38× | 13.44 | 3 |
| vaar | failed |

| create-zst | seconds, median | best | against btar | CPU seconds | memory, MB | size, MB |
|---|---:|---:|---:|---:|---:|---:|
| rargz (result differs) | 2.053 | 2.026 | 0.85× | 7.80 | 37 | 235.5 |
| bsdtar | 2.263 | 2.239 | 0.93× | 7.95 | 80 | 223.6 |
| btar | 2.425 | 2.373 | 1.00× | 9.40 | 228 | 224.3 |
| GNU tar + zstd -T0 | 2.773 | 2.727 | 1.14× | 7.43 | 55 | 223.6 |
| GNU tar | 4.712 | 4.530 | 1.94× | 6.74 | 40 | 223.6 |

| extract-zst | seconds, median | best | against btar | CPU seconds | memory, MB |
|---|---:|---:|---:|---:|---:|
| btar | 1.562 | 1.546 | 1.00× | 4.82 | 43 |
| GNU tar | 2.728 | 2.619 | 1.75× | 4.73 | 8 |
| rargz (result differs) | 3.601 | 3.568 | 2.31× | 3.47 | 7 |
| bsdtar | 3.797 | 3.704 | 2.43× | 3.54 | 11 |

## node on aarch64, Neoverse-N2

4 CPUs; tar (GNU tar) 1.35, bsdtar 3.7.2 - libarchive 3.7.2 zlib/1.3 liblzma/5.4.5 bz2lib/1.0.8 liblz4/1.9.4 libzstd/1.5.5  

#### node: 91,643 files, 688 MB

| create | seconds, median | best | against btar | CPU seconds | memory, MB |
|---|---:|---:|---:|---:|---:|
| btar | 0.252 | 0.249 | 1.00× | 0.69 | 157 |
| GNU tar | 0.781 | 0.769 | 3.10× | 0.78 | 4 |
| busybox | 0.823 | 0.815 | 3.27× | 0.82 | 3 |
| vaar | 1.247 | 1.240 | 4.95× | 1.98 | 172 |
| bsdtar | 1.390 | 1.381 | 5.52× | 1.39 | 7 |

| extract | seconds, median | best | against btar | CPU seconds | memory, MB |
|---|---:|---:|---:|---:|---:|
| btar | 0.975 | 0.962 | 1.00× | 3.13 | 222 |
| puntar (result differs) | 1.311 | 1.302 | 1.35× | 3.69 | 10 |
| GNU tar | 1.689 | 1.662 | 1.73× | 1.55 | 3 |
| bsdtar | 2.614 | 2.599 | 2.68× | 2.47 | 8 |
| busybox (result differs) | 3.611 | 3.570 | 3.71× | 3.48 | 2 |
| vaar | failed |

| list | seconds, median | best | against btar | CPU seconds | memory, MB |
|---|---:|---:|---:|---:|---:|
| btar | 0.062 | 0.061 | 1.00× | 0.06 | 5 |
| GNU tar | 0.117 | 0.117 | 1.90× | 0.12 | 3 |
| busybox | 0.131 | 0.129 | 2.12× | 0.13 | 2 |
| bsdtar | 0.246 | 0.246 | 4.00× | 0.25 | 6 |

| create-gz | seconds, median | best | against btar | CPU seconds | memory, MB | size, MB |
|---|---:|---:|---:|---:|---:|---:|
| btar | 2.082 | 2.062 | 1.00× | 7.91 | 177 | 180.8 |
| GNU tar + pigz | 5.017 | 4.883 | 2.41× | 18.26 | 5 | 181.3 |
| GNU tar | 18.020 | 18.002 | 8.65× | 18.69 | 4 | 181.5 |
| busybox | 18.058 | 18.052 | 8.67× | 18.65 | 2 | 181.5 |
| bsdtar | 18.200 | 18.154 | 8.74× | 18.20 | 7 | 181.1 |
| vaar | failed |

| extract-gz | seconds, median | best | against btar | CPU seconds | memory, MB |
|---|---:|---:|---:|---:|---:|
| btar | 1.180 | 1.177 | 1.00× | 3.83 | 61 |
| GNU tar + pigz | 2.629 | 2.624 | 2.23× | 3.83 | 3 |
| bsdtar | 3.913 | 3.893 | 3.32× | 3.77 | 8 |
| GNU tar | 3.976 | 3.972 | 3.37× | 4.91 | 3 |
| busybox (result differs) | 6.724 | 6.600 | 5.70× | 7.83 | 2 |
| vaar | failed |

| create-zst | seconds, median | best | against btar | CPU seconds | memory, MB | size, MB |
|---|---:|---:|---:|---:|---:|---:|
| btar | 1.057 | 1.049 | 1.00× | 3.97 | 212 | 163.0 |
| rargz (result differs) | 1.245 | 1.236 | 1.18× | 3.70 | 38 | 173.1 |
| GNU tar + zstd -T0 | 1.306 | 1.303 | 1.24× | 4.02 | 82 | 160.9 |
| bsdtar | 1.702 | 1.700 | 1.61× | 4.09 | 87 | 161.2 |
| GNU tar | 3.081 | 2.902 | 2.91× | 3.99 | 44 | 160.9 |

| extract-zst | seconds, median | best | against btar | CPU seconds | memory, MB |
|---|---:|---:|---:|---:|---:|
| btar | 1.171 | 1.118 | 1.00× | 3.73 | 47 |
| GNU tar | 1.947 | 1.934 | 1.66× | 2.60 | 7 |
| rargz (result differs) | 3.010 | 2.996 | 2.57× | 2.87 | 6 |
| bsdtar | 3.221 | 3.193 | 2.75× | 3.09 | 10 |

## node on x86_64, AMD EPYC 9V74 80-Core Processor

4 CPUs; tar (GNU tar) 1.35, bsdtar 3.7.2 - libarchive 3.7.2 zlib/1.3 liblzma/5.4.5 bz2lib/1.0.8 liblz4/1.9.4 libzstd/1.5.5  

#### node: 91,643 files, 688 MB

| create | seconds, median | best | against btar | CPU seconds | memory, MB |
|---|---:|---:|---:|---:|---:|
| btar | 0.266 | 0.264 | 1.00× | 0.90 | 125 |
| GNU tar | 1.134 | 1.124 | 4.25× | 1.13 | 4 |
| busybox | 1.190 | 1.183 | 4.47× | 1.19 | 3 |
| uutils tar | 1.450 | 1.440 | 5.44× | 1.45 | 8 |
| vaar | 1.699 | 1.687 | 6.38× | 2.84 | 187 |
| bsdtar | 1.892 | 1.879 | 7.10× | 1.89 | 7 |

| extract | seconds, median | best | against btar | CPU seconds | memory, MB |
|---|---:|---:|---:|---:|---:|
| btar | 1.495 | 1.490 | 1.00× | 5.08 | 223 |
| puntar (result differs) | 1.963 | 1.875 | 1.31× | 6.22 | 10 |
| GNU tar | 2.703 | 2.693 | 1.81× | 2.55 | 3 |
| bsdtar | 4.132 | 4.046 | 2.76× | 3.91 | 8 |
| busybox (result differs) | 5.599 | 5.572 | 3.75× | 5.45 | 3 |
| uutils tar | failed |
| vaar | failed |

| list | seconds, median | best | against btar | CPU seconds | memory, MB |
|---|---:|---:|---:|---:|---:|
| btar | 0.047 | 0.047 | 1.00× | 0.05 | 5 |
| GNU tar | 0.129 | 0.129 | 2.72× | 0.13 | 3 |
| uutils tar | 0.144 | 0.143 | 3.03× | 0.14 | 3 |
| busybox | 0.158 | 0.157 | 3.34× | 0.16 | 2 |
| bsdtar | 0.239 | 0.237 | 5.03× | 0.24 | 7 |

| create-gz | seconds, median | best | against btar | CPU seconds | memory, MB | size, MB |
|---|---:|---:|---:|---:|---:|---:|
| btar | 3.087 | 3.066 | 1.00× | 12.02 | 205 | 180.8 |
| GNU tar + pigz | 6.913 | 6.822 | 2.24× | 25.85 | 6 | 181.3 |
| bsdtar | 21.042 | 21.022 | 6.82× | 21.04 | 8 | 181.1 |
| GNU tar | 21.698 | 21.684 | 7.03× | 22.69 | 4 | 181.5 |
| busybox | 21.789 | 21.742 | 7.06× | 22.75 | 3 | 181.5 |
| vaar | failed |

| extract-gz | seconds, median | best | against btar | CPU seconds | memory, MB |
|---|---:|---:|---:|---:|---:|
| btar | 1.841 | 1.740 | 1.00× | 6.21 | 75 |
| GNU tar + pigz | 3.972 | 3.945 | 2.16× | 5.68 | 3 |
| GNU tar | 5.132 | 5.058 | 2.79× | 6.30 | 3 |
| bsdtar | 5.679 | 5.587 | 3.08× | 5.44 | 8 |
| busybox (result differs) | 8.968 | 8.847 | 4.87× | 10.45 | 3 |
| vaar | failed |

| create-zst | seconds, median | best | against btar | CPU seconds | memory, MB | size, MB |
|---|---:|---:|---:|---:|---:|---:|
| btar | 1.242 | 1.233 | 1.00× | 4.78 | 148 | 162.7 |
| rargz (result differs) | 1.664 | 1.639 | 1.34× | 4.43 | 39 | 172.8 |
| GNU tar + zstd -T0 | 1.690 | 1.680 | 1.36× | 3.99 | 57 | 161.0 |
| bsdtar | 2.169 | 2.158 | 1.75× | 4.66 | 88 | 161.3 |
| GNU tar | 2.495 | 2.467 | 2.01× | 3.61 | 46 | 161.0 |

| extract-zst | seconds, median | best | against btar | CPU seconds | memory, MB |
|---|---:|---:|---:|---:|---:|
| btar | 1.865 | 1.759 | 1.00× | 6.13 | 57 |
| GNU tar | 3.135 | 3.073 | 1.68× | 3.99 | 8 |
| rargz (result differs) | 4.382 | 4.330 | 2.35× | 4.24 | 7 |
| bsdtar | 4.649 | 4.549 | 2.49× | 4.44 | 10 |
