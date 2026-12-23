"""Reviewed source fingerprints. Coordinates follow moves via the anchor.

Each tuple has path, anchor, lines before it, span length and native SHA-256.
A changed condition invalidates the explanation until the exact new scope is read.
No upstream source files or line numbers are bundled.
"""

PROOFS = {
    "blur": (
        "visibility-filtering/rules/tweet_rules.rs",
        "const NSFW_HIGH_PRECISION_BLUR_NUDITY", 0, 21,
        "152f35ea130549828448455b1d0047f50eb2c8dc0991f6bfc2c533ac60a99906",
    ),
    "blur_list": (
        "visibility-filtering/rules/levels.rs",
        "const HOME_BLURS:", 0, 8,
        "13e2e031084f2aa426e7d58e149f1df211311843a3f8c3598bce3dcfaadfe2e7",
    ),
    "home": (
        "visibility-filtering/rules/levels.rs",
        "const TIMELINE_HOME:", 0, 14,
        "d8ff3105d52da7c3a9b10738de15b4ca9b3f2d4f9abb145e2c315c160f675135",
    ),
    "oon": (
        "visibility-filtering/rules/levels.rs",
        "const TIMELINE_HOME_RECOMMENDATIONS:", 0, 38,
        "d496657b386d83886e41c9b8e3f7c059f409149f20ebfeab7edc5dd627b256b9",
    ),
    "high": (
        "visibility-filtering/rules/tweet_rules.rs",
        "const NSFW_HIGH_PRECISION_DROP_NSFW_MEDIA", 0, 6,
        "bdac9f8f2551189160f489109a71d37b04eaa9b6d05051ff98c88bde6af3ebaf",
    ),
    "graphic": (
        "visibility-filtering/rules/tweet_rules.rs",
        "const GORE_AND_VIOLENCE_HIGH_PRECISION_BLUR", 0, 9,
        "2fc11e63c74adee0f583c1b30e25a00e1ca2a6d1c353daf21f3301a84cbc32c2",
    ),
    "graphic_drop": (
        "visibility-filtering/rules/tweet_rules.rs",
        "const GORE_AND_VIOLENCE_HIGH_PRECISION_DROP", 0, 9,
        "19a3a79167192c39739f8a439f42fd93ec133d9db1d7501010bbeec6b9292b23",
    ),
    "spam": (
        "visibility-filtering/rules/tweet_rules.rs",
        "const SPAM_HIGH_RECALL_DROP", 0, 6,
        "d8d7dabfbf3f90d303d4fe67735b018c2d4459f5909255c51dc450e8f5d2c267",
    ),
    "copy": (
        "visibility-filtering/rules/search_rules.rs",
        "const COPYPASTA_SPAM_ALL_VIEWERS", 0, 19,
        "e06ec8eda268459b44629816fef8ac1c72df28e2cce57250d332b4c4e3c3f1f4",
    ),
    "tabs": (
        "visibility-filtering/rules/levels.rs",
        "const SEARCH_TOP:", 0, 47,
        "2b23ae2df77a80eaba0675c868537cfd6350790fd6586a10078bc514619b7a94",
    ),
    "post": (
        "visibility-filtering/rules/levels.rs",
        "const SAFE_SEARCH_POST_DROPS", 12, 30,
        "2c9bc5439a0d11b96ac60ad579c866c28aca00b7e8b0ca5f8535f085de377b34",
    ),
    "nsfw": (
        "visibility-filtering/rules/search_rules.rs",
        "const SAFE_SEARCH_NSFW_HIGH_PRECISION_DROP", 0, 59,
        "c3ba676026b62e0b8f12ffd3571624a0fe1377d107fd5a3da30d50397c8563b8",
    ),
    "violence": (
        "visibility-filtering/rules/search_rules.rs",
        "const SAFE_SEARCH_GORE_AND_VIOLENCE_HIGH_PRECISION_DROP", 0, 29,
        "97b87b4825de5ba824303f75488faafe05d542803b710b682ddc64e04fc98606",
    ),
    "identity": (
        "visibility-filtering/ingress.rs",
        "SearchContext::from_proto", 1, 2,
        "3133b3b077d99331c424a0366ffa4306276d2e00c69e3b57c988b69498ceadd0",
    ),
    "pref": (
        "visibility-filtering-client/search.rs",
        "let safe_search = if logged_in", 2, 12,
        "d7ea2092980d01044600f5f626069b9a334e11b7ac29c7decf8b24357ed8a986",
    ),
    "active": (
        "visibility-filtering/rules/rule_spec/conditions.rs",
        "const SAFE_SEARCH_ACTIVE", 0, 4,
        "5cb925a6da45b7b95d2a1a6dce5d84478a54dca1ac82731acc0f034a6e706d94",
    ),
    "viewer": (
        "visibility-filtering/rules/rule_spec/predicates.rs",
        "Self::ViewerOptInSafeSearch =>", 0, 5,
        "fbf9442ce9838a2832faee882e3770d142e6881c9045e00c28a4a4581682aeb1",
    ),
    "soft": (
        "home-mixer/filters/non_nsfw_consumer_soft_nsfw_filter.rs",
        "fn non_nsfw_consumer_soft_nsfw_filter_requested", 0, 29,
        "c6e83853075382b09738e0acffa382a51e8231a5ae8f77750b7cee5e49527c49",
    ),
    "pipeline": (
        "home-mixer/candidate_pipeline/phoenix_candidate_pipeline.rs",
        "Box::new(NonNsfwConsumerSoftNsfwFilter)", 1, 2,
        "0163d0b7b2664791c6b3882bd9cd34a3ac836d15702404ef92e2dce81c26c5c1",
    ),
    "media": (
        "grox/flows/ptos/task_safety_ptos_special_video_filter.py",
        "def special_video_candidates(", 0, 13,
        "0122f5624a1c889889e7c744d136bb998639e8fa0ea27fdc076191d1363820ef",
    ),
    "sample": (
        "grox/flows/ptos/task_safety_ptos_general_overlay_video_filter.py",
        "videos = special_video_candidates", 3, 18,
        "1b725bd25453a80faf292f34a0af17d619c24bf4709bfa107c6d59ab4100a219",
    ),
    "overlay": (
        "grox/flows/ptos/plan_safety_ptos_general_overlay_video.py",
        "class PlanSafetyPtosGeneralOverlayVideo", 1, 30,
        "560922f7126817c78d479b8e3dd6a9e2ecfc36a5511d2875d402e97e60682169",
    ),
    "seen": (
        "home-mixer/filters/previously_seen_posts_filter.rs",
        "fn exempt_from_cross_account(", 0, 33,
        "efad1dd54b837f06226f6fa651e9f0200e130da5335191ca0ccceb14a110a643",
    ),
    "seen_use": (
        "home-mixer/candidate_pipeline/phoenix_candidate_pipeline.rs",
        "Box::new(PreviouslySeenPostsFilter)", 0, 1,
        "6d8ba7f8ca06f897d00a2104493349408eb7e1ff8006e123e9e0b607ee8165ef",
    ),
    "old_blur": (
        "visibility-filtering/rules/tweet_rules.rs",
        "family(RuleId::NsfwHighPrecision)", 3, 14,
        "84032533362b49b36fee14335cc90c7c6aee541babe4cd4ee03af9cad6420bf0",
    ),
    "old_gore": (
        "visibility-filtering/rules/tweet_rules.rs",
        "family(RuleId::GoreAndViolenceHighPrecision)", 1, 6,
        "412735564767b7076000d310d05358380a916d624046b8c500ec568d56dc4008",
    ),
    "old_list": (
        "visibility-filtering/rules/tweet_rules.rs",
        "nsfw_high_precision::blurs()", 2, 5,
        "f2cce541cac6ff9dde9b5c24fedaf2c391922283d3d1825f69ede495b552555c",
    ),
    "old_spam": (
        "visibility-filtering/rules/tweet_rules.rs",
        "label_drop(RuleId::SpamHighRecall", 3, 7,
        "fb2295bb65b87c894507a0a449ecb874e4e60ad8bcdc001d813c4596b97609a0",
    ),
    "old_seen": (
        "home-mixer/filters/previously_seen_posts_filter.rs",
        "let seen_ids:", 12, 21,
        "9a394d6ae92d4ed8b8f0350a7226c5063b4c0a29ade66ba443efe9e97a3ef501",
    ),
    "old_seen_use": (
        "home-mixer/candidate_pipeline/phoenix_candidate_pipeline.rs",
        "Box::new(PreviouslySeenPostsFilter)", 0, 1,
        "6d8ba7f8ca06f897d00a2104493349408eb7e1ff8006e123e9e0b607ee8165ef",
    ),
    # Revised label helper and rule groups. Keep the earlier spans for historical pins.
    "blur_v2": (
        "visibility-filtering/rules/tweet_rules.rs",
        "const NSFW_HIGH_PRECISION_BLUR_NUDITY", 2, 23,
        "541e2af21bb1debed9dcbe095e4cb0ec1e99d333fa76c7d9aae4a2c86fac027b",
    ),
    "graphic_v2": (
        "visibility-filtering/rules/tweet_rules.rs",
        "const GORE_AND_VIOLENCE_HIGH_PRECISION_BLUR", 0, 9,
        "d5e56b34d30d56ac54361efdd8e7bfc94b6d3e060b24f05ce591d7f551519b65",
    ),
    "home_v2": (
        "visibility-filtering/rules/levels.rs",
        "const TIMELINE_HOME:", 0, 13,
        "efa2e0f1a77dd87a466c2900c3601e1969a1291192316e6c8086424e47525ebd",
    ),
    "oon_v2": (
        "visibility-filtering/rules/levels.rs",
        "const TIMELINE_HOME_RECOMMENDATIONS:", 0, 34,
        "157df9023e0e15fbd1cfb067cc189fc2cd08d442e168c4a692b8ee8236a88899",
    ),
    "copy_v2": (
        "visibility-filtering/rules/search_rules.rs",
        "const COPYPASTA_SPAM_ALL_VIEWERS", 0, 14,
        "264365d1058b3e1cefd37ae9fc42951573e25a8004b0b70e7506f4b442668e1e",
    ),
    "tabs_v2": (
        "visibility-filtering/rules/levels.rs",
        "const SEARCH_TOP:", 0, 45,
        "6617450c23e5a91b8ae3f66dcb4001d4cbe11dcc6c841d31dc87a1ea501129c7",
    ),
    "post_v2": (
        "visibility-filtering/rules/levels.rs",
        "const SAFE_SEARCH_POST_DROPS", 18, 36,
        "27605102c241fca7214fc040be3b5192374315edac8860c53c53913a04cd2d39",
    ),
    "nsfw_v2": (
        "visibility-filtering/rules/search_rules.rs",
        "const SAFE_SEARCH_NSFW_HIGH_PRECISION_DROP", 0, 41,
        "8ef62436ede195064328719462911dd777c39637903ceeffd99899c1927fd7a0",
    ),
    "violence_v2": (
        "visibility-filtering/rules/search_rules.rs",
        "const SAFE_SEARCH_GORE_AND_VIOLENCE_HIGH_PRECISION_DROP", 0, 23,
        "eabcf004704745b7002c5bc829575744f860e6dcefb30ea7e2892aae6ded9b71",
    ),
    "active_v2": (
        "visibility-filtering/rules/search_rules.rs",
        "const fn safe_search_tweet_label_drop", 0, 8,
        "086c8b5bd95889aeed291792f9bc0e0363bd7be447da3411178dfa02487fc0fb",
    ),
    # Conditional in-network terms. Check routing, both bindings and defaults together.
    "in_gate": (
        "xai-value-model/scoring.rs",
        "fn dormant_in_network_term(", 0, 11,
        "c3a54384a898d7d14884c425999d64cd3e69e9bd3a72829f458dc32db47f6873",
    ),
    "in_product": (
        "xai-value-model/scoring.rs",
        "fn apply(", 0, 3,
        "c4448fb06d939c50ab9991479c90b4b1c26fdaf0d57ecf7e89d4da07ac08dbae",
    ),
    "in_route": (
        "xai-value-model/scoring.rs",
        "let dormant =", 1, 2,
        "5be698f0c6def4aadfc67728b590f1b2c031b8e6e5cea1b627006f6492daaa74",
    ),
    "in_terms": (
        "xai-value-model/scoring.rs",
        "scores.dormant_in_network_favorite_score,", 3, 42,
        "d7e64c56bc16dd9a6452afdd3728a45c12062430dc1f03b95a597b4e6c8a7db1",
    ),
    "in_defaults": (
        "vm-ranker/params.rs",
        "DormantInNetworkFavoriteWeight,", 1, 36,
        "11a3cacdf1beccfcee4d7c46d994304b39fdc760e1c2dab728ee3c92c5a82bf1",
    ),
    "in_binding": (
        "vm-ranker/scoring/value_model.rs",
        "dormant_in_network_favorite: params.get(", 0, 6,
        "c7278fc1a937d79f3976cb2c887b7a97d6f5bd0a9dfd5ed6af7c03f8392fb2c8",
    ),
    "in_home": (
        "home-mixer/scorers/value_model.rs",
        "dormant_in_network_favorite: 0.0,", 0, 6,
        "0b0f2975378acc28b3ecbbd60cd50c0750461f885ecfe518aa6580a04e90f3f7",
    ),
}
