# json.ak — stdlib.json (JSON saafi ah oo xusuusta ku jira)
# Ku socodsii:  python main.py run examples/stdlib/json.ak
#
# stdlib.json waxay leedahay kaliya parse() iyo stringify(); ma jiro
# read()/write() ama fayl/network.

soo_geli stdlib.json as j

xog = j.parse('{"magac": "Aamu", "fasallo": [1, 2.5, true, null], "ok": false}')
daabac("magac:", xog["magac"])
daabac("fasallo:", xog["fasallo"])
daabac("len:", len(xog["fasallo"]))
daabac("stringify:", j.stringify(xog))
daabac("indent=2:")
daabac(j.stringify(xog, indent=2))

liiska = j.parse("[1, 2, 3]")
liiska.append(4)
daabac("liiska:", j.stringify(liiska))
daabac("round-trip:", j.stringify(j.parse(j.stringify(xog))) == j.stringify(xog))
