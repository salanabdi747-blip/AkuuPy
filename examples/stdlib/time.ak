# time.ak — stdlib.waqti (waqtiga ISO-8601)
# Ku socodsii:  python main.py run examples/stdlib/time.ak
#
# now() iyo now_utc() waxay soo celiyaan waqtiga hadda; tusaalahan wuxuu
# isticmaalaa taariikho go'an si natiijadu u noqoto mid joogto ah.

soo_geli stdlib.waqti as w

daabac(w.format("2026-12-27", "YYYY-MM-DD"))
daabac(w.format("2026-12-27T09:05:07+03:00", "YYYY-MM-DD HH:mm:SS OFFSET"))
daabac(w.format("2026-12-27T09:05:07Z", "\\YYYY \\\\ MM"))
daabac("add days:", w.add("2026-12-27", days=1))
daabac("add offset:", w.add("2026-12-27T01:02:03+02:00", hours=2, minutes=30))
daabac("add negative:", w.add("2026-12-27T01:02:03", days=-1, seconds=1))
daabac("diff days:", w.diff("2026-12-27", "2026-12-28"))
daabac("diff seconds:", w.diff("2026-12-27T23:59:59Z", "2026-12-28T00:00:00Z"))
