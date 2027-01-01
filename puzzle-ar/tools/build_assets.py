"""Straighten the puzzle picture and cut out the animated pieces.

usage: python3 build_assets.py SOURCE_IMAGE OUT_DIR
The numbers below fit the Amazon listing image; replace them when the
straight-down photos of the real puzzle arrive.
"""
import json, sys, os
import cv2, numpy as np

src_path, out = sys.argv[1], sys.argv[2]
os.makedirs(out, exist_ok=True)
W, H = 1656, 1440          # straightened map, in source pixels
ANGLE, CORNER = 5.5, (213, 1817.)   # rotation and bottom-left corner in source

# Hinge y for buildings is the lowest polygon point.
BUILD = {
 'gallery': [(330,128),(342,128),(345,165),(375,180),(376,200),(408,202),(408,320),(405,333),(412,375),(426,372),(428,470),(430,480),(428,500),(428,560),(412,585),(412,628),(190,628),(190,490),(205,470),(208,420),(240,345),(258,325),(258,245),(275,203),(298,200),(305,180),(325,165)],
 'hotel': [(623,452),(632,452),(640,490),(648,540),(662,560),(664,578),(700,598),(712,575),(765,572),(768,612),(764,665),(738,690),(728,745),(712,800),(706,862),(530,862),(530,800),(503,780),(494,690),(486,610),(484,570),(545,573),(560,590),(595,590),(597,562),(606,540),(612,490)],
 'tower': [(960,0),(974,0),(978,95),(985,160),(1005,180),(1005,215),(1025,228),(1050,262),(1052,545),(1085,560),(1088,735),(1000,778),(980,790),(935,822),(925,870),(875,852),(800,790),(795,712),(845,692),(843,515),(877,498),(876,240),(905,190),(935,165),(955,95)],
 'construction': [(1190,170),(1205,170),(1210,215),(1235,218),(1285,255),(1285,330),(1290,400),(1306,440),(1306,530),(1316,545),(1318,710),(1275,724),(1235,690),(1110,640),(1106,310),(1118,250),(1160,212)],
 'spire': [(1452,300),(1458,300),(1465,360),(1485,390),(1503,450),(1510,590),(1527,620),(1530,735),(1565,770),(1568,885),(1455,945),(1362,905),(1365,775),(1383,740),(1383,560),(1400,530),(1402,450),(1420,390),(1446,360)],
 'casino': [(1136,697),(1139,1010),(1060,1060),(1020,1086),(985,1082),(932,1060),(930,835),(960,800),(985,770),(1085,728)],
 'whitetower': [(738,668),(743,668),(752,720),(765,775),(776,800),(776,850),(783,900),(783,985),(800,1040),(820,1045),(833,1075),(833,1120),(847,1140),(847,1215),(740,1268),(705,1240),(665,1195),(662,1050),(680,1020),(678,935),(703,920),(703,850),(708,790),(728,735)],
 'hospital': [(373,794),(408,808),(440,848),(440,920),(455,960),(465,985),(462,1040),(400,1075),(375,1080),(295,1040),(287,870),(303,855),(303,830)],
 'library': [(828,242),(838,262),(842,300),(905,345),(905,385),(858,408),(850,470),(800,480),(720,432),(700,395),(628,368),(626,318),(700,258),(745,255),(812,290),(815,262)],
}

MOVE = {
 'bus': [(836,998),(848,985),(868,968),(890,968),(900,972),(912,980),(912,1015),(908,1030),(895,1043),(870,1045),(855,1053),(825,1049),(814,1042),(814,1032),(830,1027),(834,1018)],
 'ferry': [(1471,1034),(1482,1036),(1484,1044),(1516,1056),(1515,1066),(1530,1070),(1536,1082),(1532,1108),(1500,1130),(1455,1146),(1420,1146),(1400,1124),(1412,1106),(1414,1088),(1428,1086),(1440,1090),(1440,1066),(1452,1062),(1470,1052)],
 'barge': [(1168,1326),(1190,1316),(1232,1340),(1232,1362),(1238,1372),(1232,1384),(1120,1437),(1092,1437),(1080,1424),(1080,1386),(1092,1380),(1104,1388),(1168,1364)],
 'seaplane': [(1518,1266),(1534,1260),(1554,1270),(1568,1262),(1578,1264),(1580,1256),(1590,1253),(1590,1272),(1598,1278),(1586,1290),(1592,1300),(1584,1308),(1564,1306),(1556,1316),(1548,1312),(1536,1312),(1524,1300),(1536,1294),(1530,1284),(1518,1276)],
 'biplane': [(730,930),(738,920),(746,922),(752,930),(770,938),(788,930),(800,928),(800,942),(788,948),(798,958),(796,972),(784,976),(768,976),(758,966),(742,976),(734,972),(748,956),(730,948)],
 'taxi': [(440,800),(460,802),(464,784),(482,776),(484,796),(490,800),(497,812),(494,824),(480,824),(464,834),(460,845),(448,845),(444,832),(438,822)],
 'pinkcar': [(1242,1242),(1258,1238),(1270,1225),(1284,1226),(1302,1242),(1306,1264),(1292,1276),(1280,1276),(1250,1262),(1242,1254)],
 'redcar': [(1154,1242),(1168,1233),(1182,1234),(1198,1248),(1200,1262),(1212,1264),(1221,1272),(1220,1282),(1204,1288),(1188,1284),(1152,1266)],
 'greencar': [(918,1222),(934,1208),(952,1198),(972,1206),(988,1222),(991,1238),(978,1250),(952,1258),(942,1268),(930,1264),(914,1254),(914,1240)],
 'purplecar': [(541,306),(570,290),(588,300),(588,318),(596,330),(592,342),(564,350),(560,362),(548,364),(538,352),(522,350),(516,336),(526,326),(542,322)],
 'limecar': [(452,334),(472,324),(500,340),(506,366),(494,384),(474,388),(440,368),(434,352),(442,338)],
 'blueplane': [(96,1096),(104,1092),(130,1102),(144,1098),(150,1086),(162,1084),(162,1100),(172,1110),(158,1120),(164,1132),(156,1142),(140,1136),(128,1146),(116,1144),(100,1130),(116,1122),(98,1110)],
}

# Road or river direction under each vehicle (x, y down), used to continue its stripes.
ALONG = dict.fromkeys(MOVE, (-.87, .5)) | {'redcar': (.84, .55), 'pinkcar': (.84, .55), 'limecar': (.83, .56), 'biplane': (0, 1)}

def erase(img, mask, d):
    """Fill the mask by blending the pixels found at both ends along direction d."""
    d = np.array(d)/np.hypot(*d); res = img.astype(float).copy(); h, w = mask.shape
    soft = cv2.GaussianBlur(img, (3, 3), 0).astype(float)
    for y, x in zip(*np.nonzero(mask)):
        ends = []
        for sgn in (1, -1):
            for k in range(1, 400):
                i, j = int(round(x+sgn*k*d[0])), int(round(y+sgn*k*d[1]))
                if not (0 <= i < w and 0 <= j < h): break
                if not mask[j, i]: ends.append((1/k, soft[j, i])); break
        if ends: res[y, x] = sum(a*c for a, c in ends)/sum(a for a, _ in ends)
    res = np.clip(res, 0, 255).astype(np.uint8)
    return np.where(mask[..., None] > 0, cv2.medianBlur(res, 5), img)

src = cv2.imread(src_path)
t = np.deg2rad(ANGLE); c = np.array(CORNER)
u = np.array([np.cos(t), np.sin(t)]); v = np.array([np.sin(t), -np.cos(t)])
M = cv2.getAffineTransform(np.float32([c+v*H, c+u*W+v*H, c]), np.float32([[0,0],[W,0],[0,H]]))
flat = cv2.warpAffine(src, M, (W, H), flags=cv2.INTER_CUBIC)

# The listing picture has loose pieces over the bottom-left corner: fill with water.
gap = np.zeros((H, W), np.uint8)
cv2.fillPoly(gap, [np.int32([(0,1202),(45,1202),(52,1160),(112,1160),(120,1205),(192,1196),(192,1168),(214,1168),(232,1215),(234,1300),(222,1440),(0,1440)])], 255)
patch = np.full_like(flat, (255, 190, 104))
rng = np.random.default_rng(4)
for _ in range(34):
    x, y = rng.integers(0, 220), rng.integers(1210, 1436); n = rng.integers(12, 34)
    pts = [(int(x+i*n/6), int(y-i*n/14+2*np.sin(i*2))) for i in range(7)]
    cv2.polylines(patch, [np.int32(pts)], False, (120, 70, 25), 1, cv2.LINE_AA)
a = cv2.GaussianBlur(gap, (5, 5), 0)[..., None] / 255.
flat = (patch*a + flat*(1-a)).astype(np.uint8)
cv2.imwrite(f'{out}/map.jpg', flat, [cv2.IMWRITE_JPEG_QUALITY, 88])

def cut(name, poly, up=2, rim=3):
    """Cut-out with a cream paper rim, upscaled, as WebP with alpha."""
    p = np.array(poly, float); pad = rim+2
    x0, y0 = np.floor(p.min(0)).astype(int)-pad; x1, y1 = np.ceil(p.max(0)).astype(int)+pad
    big = cv2.copyMakeBorder(flat, 20, 20, 20, 20, cv2.BORDER_REPLICATE)[y0+20:y1+20, x0+20:x1+20]
    big = cv2.resize(big, None, fx=up, fy=up, interpolation=cv2.INTER_CUBIC)
    m = np.zeros(big.shape[:2], np.uint8)
    cv2.fillPoly(m, [np.int32((p-(x0, y0))*up)], 255, cv2.LINE_AA)
    r = cv2.dilate(m, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (rim*up*2-1,)*2))
    k = m[..., None]/255.
    rgb = big*k + np.array((226, 244, 252))*(1-k)
    cv2.imwrite(f'{out}/{name}.webp', np.dstack([rgb, r]).astype(np.uint8), [cv2.IMWRITE_WEBP_QUALITY, 86])
    return [int(x0), int(y0), int(x1-x0), int(y1-y0)]

meta = {'W': W, 'H': H, 'build': {}, 'move': {}}
for n, p in BUILD.items():
    meta['build'][n] = cut(n, p)
for n, p in MOVE.items():
    meta['move'][n] = cut(n, p, 3, 2)
    # background patch that hides the printed vehicle once the cut-out drives off
    m = np.zeros((H, W), np.uint8); cv2.fillPoly(m, [np.int32(p)], 255); m = cv2.dilate(m, np.ones((7,7), np.uint8))
    x, y, w, h = meta['move'][n]; q = 12
    X0, Y0, X1, Y1 = max(x-q,0), max(y-q,0), min(x+w+q,W), min(y+h+q,H)
    fill = erase(flat, m, ALONG[n])[Y0:Y1, X0:X1]
    al = cv2.GaussianBlur(m[Y0:Y1, X0:X1], (5, 5), 0)
    cv2.imwrite(f'{out}/{n}_bg.webp', np.dstack([fill, al]), [cv2.IMWRITE_WEBP_QUALITY, 85])
    meta['move'][n] += [X0, Y0, X1-X0, Y1-Y0]
json.dump(meta, open(f'{out}/meta.json', 'w'))
