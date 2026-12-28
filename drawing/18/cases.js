window.S18 = [
 {
  "id": "ember",
  "title": "烤霞 · 三瓣酥 · 角纹版",
  "copy": [
   "烤霞",
   "抱住第一只可颂",
   "原图复跑",
   "头上两道角纹，耳下两绺卷毛，怀里三瓣酥皮。看这些起伏能否在去掉颜色之后依然清晰。"
  ],
  "zones": [
   [
    "角纹",
    "front",
    0.392,
    0.217,
    3.65
   ],
   [
    "耳下卷毛",
    "left",
    0.465,
    0.505,
    3.1
   ],
   [
    "三瓣酥皮",
    "front",
    0.5,
    0.77,
    3.15
   ],
   [
    "尾巴",
    "back",
    0.54,
    0.83,
    3.1
   ]
  ],
  "wish": "今晚我想把第一只可颂抱成一只暖手炉。",
  "story": "今天的面团悄悄长出了三片花瓣。烤霞把左边一瓣分给早起的邮差，右边一瓣留给你，抱着最胖的那一瓣，等你收工后一起吃。",
  "notes": [
   "四张图与上轮逐张相同。右前 45° 意向单独保留，便于检查转到斜侧后的真实体量。"
  ],
  "hero": "inputs/web18-ember/intent.png",
  "source": {
   "front": "inputs/web18-ember/01-front.png",
   "left": "inputs/web18-ember/02-right.png",
   "back": "inputs/web18-ember/03-back.png",
   "right": "inputs/web18-ember/04-left.png",
   "intent45": "inputs/web18-ember/intent.png"
  },
  "files": [
   {
    "file": "01-front.png",
    "slot": "正面",
    "sha256": "7e1f7676e7c7b25b9900404a6a1346793677d5b22bbab61b513e2ced41520c22",
    "size": [
     912,
     912
    ]
   },
   {
    "file": "02-right.png",
    "slot": "角色右侧 · 脸朝右",
    "sha256": "ce8694678d41647d36732fa02ecbd5ccc314fc0a2ac4d6a00ff54bb15b09f4ce",
    "size": [
     912,
     912
    ]
   },
   {
    "file": "03-back.png",
    "slot": "背面",
    "sha256": "5105301592fcaf096d6fae664dbe6845d696b7a6296b42632729ae3c38646eff",
    "size": [
     912,
     912
    ]
   },
   {
    "file": "04-left.png",
    "slot": "角色左侧 · 脸朝左",
    "sha256": "4369f3fb5cdd700ff6efe8794a8b968b4aaa51d6577e4d6cdbc0bb564253d891",
    "size": [
     912,
     912
    ]
   }
  ],
  "identical": true,
  "folder": "inputs/web18-ember/",
  "kit": "inputs/web18-ember/four.zip",
  "manifest": "inputs/web18-ember/handoff.json",
  "inp": "inputs/web18-ember/gate.json",
  "tilt": [
   19.9765,
   20.0145
  ],
  "margins": {
   "head": 1.253,
   "body": 0.551
  },
  "obliqueRange": [
   -11.71,
   4.85
  ],
  "service": "https://3d.hunyuan.tencent.com/studio/creation/model/high",
  "old": {
   "front": "../17/media/ember-crest/raw-front.png",
   "left": "../17/media/ember-crest/raw-left.png",
   "back": "../17/media/ember-crest/raw-back.png",
   "right": "../17/media/ember-crest/raw-right.png",
   "intent45": "../17/media/ember-crest/four-45.png"
  },
  "shell": {
   "photos": {
    "front": "../17/media/ember-crest/clay-front.png",
    "left": "../17/media/ember-crest/clay-side.png",
    "back": "../17/media/ember-crest/clay-back.png",
    "intent45": "../17/media/ember-crest/clay-intent45.png"
   },
   "cheek": {
    "count": 7099,
    "coverage": 0.96454,
    "median_mm": 3.159,
    "p90_mm": 6.885,
    "within_one": 0.255952
   },
   "side": {
    "count": 39034,
    "coverage": 0.84709,
    "median_mm": 0.627,
    "p90_mm": 6.848,
    "within_one": 0.566506
   },
   "note": "只统计原模和装配后同时命中的投影射线。侧面取高度 55 至 95 mm、前后各 18 mm。正面取高度 65 至 88 mm、距中心 29 至 39 mm。",
   "raw": [
    0.52,
    1.412
   ],
   "final": [
    0.41,
    1.285
   ]
  },
  "previous": {
   "front": "../17/media/ember-crest/input-front.png",
   "left": "../17/media/ember-crest/input-left.png",
   "back": "../17/media/ember-crest/input-back.png",
   "right": "../17/media/ember-crest/input-right.png",
   "intent45": "inputs/web18-ember/intent.png"
  },
  "control": {
   "mean": 0.9393,
   "worst": 0.9334,
   "max_p95_mm": 3.3634,
   "passed": true,
   "errors": [],
   "oblique": 0.8382,
   "relative": 18.649,
   "folds": [
    0.52,
    1.412
   ],
   "scores": {
    "front": 0.9457,
    "left": 0.9334,
    "back": 0.9409,
    "right": 0.9374
   }
  },
  "new": {
   "photos": {
    "front": "media/raw-front.png",
    "left": "media/raw-left.png",
    "back": "media/raw-back.png",
    "right": "media/raw-right.png",
    "intent45": "media/raw-intent45.png"
   },
   "stats": {
    "mean": 0.9542,
    "worst": 0.9409,
    "max_p95_mm": 1.8028,
    "passed": true,
    "errors": [],
    "oblique": 0.8378,
    "relative": 20.841,
    "folds": [
     1.987,
     1.265
    ],
    "scores": {
     "front": 0.9652,
     "left": 0.9482,
     "back": 0.9626,
     "right": 0.9409
    }
   },
   "report": "evidence/raw/projection-review.html",
   "triangles": 1996738,
   "sha256": "ed0eeda60b9f604ac4c2f5440b0d2378f612ea060d00df2508b89aed131f4359",
   "trial": {
    "url": "index.html#make",
    "grams": 84.48,
    "seconds": 22380
   },
   "shell": {
    "photos": {
     "front": "media/clay-front.png",
     "left": "media/clay-left.png",
     "back": "media/clay-back.png",
     "right": "media/clay-right.png",
     "intent45": "media/clay-intent45.png"
    },
    "cheek": {
     "count": 7144,
     "coverage": 0.97065,
     "median_mm": 7.772,
     "p90_mm": 12.162,
     "within_one": 0.068169
    },
    "side": {
     "count": 38506,
     "coverage": 0.83563,
     "median_mm": 3.692,
     "p90_mm": 8.918,
     "within_one": 0.282969
    },
    "note": "只统计原模和装配后同时命中的投影射线。侧面取高度 55 至 95 mm、前后各 18 mm。正面取高度 65 至 88 mm、距中心 29 至 39 mm。",
    "raw": [
     1.987,
     1.265
    ],
    "final": [
     2.242,
     1.459
    ]
   }
  }
 },
 {
  "id": "sprig",
  "title": "眠梭 · 初醒",
  "copy": [
   "眠梭",
   "替星星守夜",
   "原图复跑",
   "检查翅膀的三层褶边、上扬的额卷和怀里的星星。星星的颜色很醒目，白模还要看得见五角。"
  ],
  "zones": [
   [
    "额卷",
    "front",
    0.5,
    0.2,
    3.0
   ],
   [
    "翅膀",
    "front",
    0.25,
    0.487,
    3.15
   ],
   [
    "小星星",
    "front",
    0.5,
    0.76,
    3.2
   ]
  ],
  "wish": "我想替你把昨晚的梦，再抱五分钟。",
  "story": "昨夜，眠梭在熄灯后的剧场捡到一颗忘了谢幕的星。它说只想再眯五分钟。天亮时，眠梭已经把它裹进自己的睡袋。",
  "notes": [
   "按不同截面估算，衣身右前宽度比意向多 21.7% 至 44.6%。需复核侧面纵深。",
   "浅色翅膀边缘会影响轮廓测量，头侧固定位置需看三维截面。"
  ],
  "hero": "inputs/web18-sprig/intent.png",
  "source": {
   "front": "inputs/web18-sprig/01-front.png",
   "left": "inputs/web18-sprig/02-right.png",
   "back": "inputs/web18-sprig/03-back.png",
   "right": "inputs/web18-sprig/04-left.png",
   "intent45": "inputs/web18-sprig/intent.png"
  },
  "files": [
   {
    "file": "01-front.png",
    "slot": "正面",
    "sha256": "fdc65568f200abaf7691644e699f0185f029fc8f8fed30fab9beef4a5af9e9ea",
    "size": [
     912,
     912
    ]
   },
   {
    "file": "02-right.png",
    "slot": "角色右侧 · 脸朝右",
    "sha256": "efcdfd62e67e0efa5a18fb64446435ddd727b0d2b9cf064e088d20a62a562c49",
    "size": [
     912,
     912
    ]
   },
   {
    "file": "03-back.png",
    "slot": "背面",
    "sha256": "c5231742bd6a31607c887eb37093bc6a8484b63ecf4864f49e73a422e1519fbb",
    "size": [
     912,
     912
    ]
   },
   {
    "file": "04-left.png",
    "slot": "角色左侧 · 脸朝左",
    "sha256": "66acd24bca526583a9a2ae8392d90a83fc5db067aba088f68dc72a5045dcaf68",
    "size": [
     912,
     912
    ]
   }
  ],
  "identical": true,
  "folder": "inputs/web18-sprig/",
  "kit": "inputs/web18-sprig/four.zip",
  "manifest": "inputs/web18-sprig/handoff.json",
  "inp": "inputs/web18-sprig/gate.json",
  "tilt": [
   19.4595,
   20.5963
  ],
  "margins": {
   "head": -2.799,
   "body": 1.203
  },
  "obliqueRange": [
   21.67,
   44.59
  ],
  "service": "https://3d.hunyuan.tencent.com/studio/creation/model/high",
  "old": {
   "front": "../17/media/sprig-b/raw-front.png",
   "left": "../17/media/sprig-b/raw-left.png",
   "back": "../17/media/sprig-b/raw-back.png",
   "right": "../17/media/sprig-b/raw-right.png",
   "intent45": "../17/media/sprig-b/four-45.png"
  },
  "shell": {
   "photos": {
    "front": "../17/media/sprig-b/clay-front.png",
    "left": "../17/media/sprig-b/clay-side.png",
    "back": "../17/media/sprig-b/clay-back.png",
    "intent45": "../17/media/sprig-b/clay-intent45.png"
   },
   "cheek": {
    "count": 5897,
    "coverage": 0.80122,
    "median_mm": 6.802,
    "p90_mm": 14.686,
    "within_one": 0.036459
   },
   "side": {
    "count": 38774,
    "coverage": 0.84145,
    "median_mm": 2.222,
    "p90_mm": 6.986,
    "within_one": 0.416774
   },
   "note": "只统计原模和装配后同时命中的投影射线。侧面取高度 55 至 95 mm、前后各 18 mm。正面取高度 65 至 88 mm、距中心 29 至 39 mm。",
   "raw": [
    0.018,
    1.325
   ],
   "final": [
    0.022,
    1.196
   ]
  },
  "previous": {
   "front": "../17/media/sprig-b/input-front.png",
   "left": "../17/media/sprig-b/input-left.png",
   "back": "../17/media/sprig-b/input-back.png",
   "right": "../17/media/sprig-b/input-right.png",
   "intent45": "inputs/web18-sprig/intent.png"
  },
  "control": {
   "mean": 0.9249,
   "worst": 0.9125,
   "max_p95_mm": 4.0311,
   "passed": true,
   "errors": [],
   "oblique": 0.8457,
   "relative": 16.242,
   "folds": null,
   "scores": {
    "front": 0.9427,
    "left": 0.9125,
    "back": 0.9298,
    "right": 0.9144
   }
  },
  "new": null
 },
 {
  "id": "dew-wide",
  "title": "眠梭 · 搭便车",
  "copy": [
   "搭便车",
   "陪蜗牛走完一片叶子",
   "叶毯加宽",
   "左上角的一只小蜗牛会绕到背面的右边。这次把卷边向两侧展开，给叶毯里的固定座腾出位置。"
  ],
  "zones": [
   [
    "蜗牛",
    "left",
    0.45,
    0.311,
    3.7
   ],
   [
    "月牙",
    "right",
    0.576,
    0.49,
    3.3
   ],
   [
    "叶毯",
    "front",
    0.5,
    0.799,
    2.7
   ]
  ],
  "wish": "我想带一只比梦走得还慢的朋友回家。",
  "story": "眠梭在回家的路上遇见一只迷路的蜗牛。它把叶毯拉到下巴，让小乘客睡在发卷里。两人约好，天亮前只走完一片叶子。",
  "notes": [
   "衣身最小投影余量由 -4.13 mm 变为 +2.34 mm。头侧一处仍接近边界。",
   "按不同截面估算，衣身右前宽度比意向多 24.4% 至 47.3%。需复核侧面纵深。"
  ],
  "hero": "inputs/web18-dew-wide/intent.png",
  "source": {
   "front": "inputs/web18-dew-wide/01-front.png",
   "left": "inputs/web18-dew-wide/02-right.png",
   "back": "inputs/web18-dew-wide/03-back.png",
   "right": "inputs/web18-dew-wide/04-left.png",
   "intent45": "inputs/web18-dew-wide/intent.png"
  },
  "files": [
   {
    "file": "01-front.png",
    "slot": "正面",
    "sha256": "369ad40ae54fd257b22c3af8205b3d5749e19182c60d67a0bcb0eabd2665fb21",
    "size": [
     912,
     912
    ]
   },
   {
    "file": "02-right.png",
    "slot": "角色右侧 · 脸朝右",
    "sha256": "966e09824be7d808240819e1d3673fb7a5f3800015588ca62fb3506275b57aa2",
    "size": [
     912,
     912
    ]
   },
   {
    "file": "03-back.png",
    "slot": "背面",
    "sha256": "bad59ad1a88a5262bfa905f7c325298aa14eca5a74d1549ef4d888915c3343bb",
    "size": [
     912,
     912
    ]
   },
   {
    "file": "04-left.png",
    "slot": "角色左侧 · 脸朝左",
    "sha256": "2e35ea186f6799adcd3bb381ceeae9ede44ac6a3cabd87129b4b869075758b99",
    "size": [
     912,
     912
    ]
   }
  ],
  "identical": false,
  "folder": "inputs/web18-dew-wide/",
  "kit": "inputs/web18-dew-wide/four.zip",
  "manifest": "inputs/web18-dew-wide/handoff.json",
  "inp": "inputs/web18-dew-wide/gate.json",
  "tilt": [
   19.0416,
   18.6094
  ],
  "margins": {
   "head": -0.015,
   "body": 2.341,
   "previous": -4.128
  },
  "obliqueRange": [
   24.4,
   47.3
  ],
  "service": "https://3d.hunyuan.tencent.com/studio/creation/model/high",
  "old": {
   "front": "../17/media/dew-n/raw-front.png",
   "left": "../17/media/dew-n/raw-left.png",
   "back": "../17/media/dew-n/raw-back.png",
   "right": "../17/media/dew-n/raw-right.png",
   "intent45": "../17/media/dew-n/four-45.png"
  },
  "shell": {
   "photos": {
    "front": "../17/media/dew-n/clay-front.png",
    "left": "../17/media/dew-n/clay-side.png",
    "back": "../17/media/dew-n/clay-back.png",
    "intent45": "../17/media/dew-n/clay-intent45.png"
   },
   "cheek": {
    "count": 7302,
    "coverage": 0.99212,
    "median_mm": 1.131,
    "p90_mm": 8.7,
    "within_one": 0.461791
   },
   "side": {
    "count": 38658,
    "coverage": 0.83893,
    "median_mm": 0.636,
    "p90_mm": 4.846,
    "within_one": 0.582932
   },
   "note": "只统计原模和装配后同时命中的投影射线。侧面取高度 55 至 95 mm、前后各 18 mm。正面取高度 65 至 88 mm、距中心 29 至 39 mm。",
   "raw": [
    0.114,
    0.257
   ],
   "final": [
    0.088,
    0.2
   ]
  },
  "previous": {
   "front": "../17/media/dew-n/input-front.png",
   "left": "../17/media/dew-n/input-left.png",
   "back": "../17/media/dew-n/input-back.png",
   "right": "../17/media/dew-n/input-right.png",
   "intent45": "inputs/web18-dew-wide/intent.png"
  },
  "control": {
   "mean": 0.9168,
   "worst": 0.8863,
   "max_p95_mm": 4.3157,
   "passed": true,
   "errors": [],
   "oblique": 0.7971,
   "relative": 17.625,
   "folds": null,
   "scores": {
    "front": 0.9418,
    "left": 0.9206,
    "back": 0.9185,
    "right": 0.8863
   }
  },
  "new": null
 }
];
