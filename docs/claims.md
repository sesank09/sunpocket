# What we can and cannot claim

| Claim | Status | Evidence |
| --- | --- | --- |
| Sun positions are accurate | Supported, against another algorithm | `python scripts/solar_error.py` |
| Shadow lengths are right for box-shaped buildings | Supported, analytically | `test_ten_metre_wall_casts_the_analytic_shadow` |
| A step-free request never uses steps or unknown paths | Supported, for the recorded site data | `test_planning.py` |
| A recommended stay is clear at every sampled minute | Supported, in the model | `test_plans_are_honoured_by_the_minute_series` |
| It beats walking to the nearest seat | Supported for the default demo request only: 30 clear minutes against 0 | Comparison table in the app |
| Closing a path changes the plan without changing the shared model | Supported | `test_saved_scenarios` |
| There is a public working version | Supported, on GitHub Pages with the planner in the browser | https://sesank09.github.io/sunpocket/ |
| It runs on AWS | **Not yet.** The template is written but has not been deployed | Needs `docs/evidence/aws-api.json` |
| It predicts real sunlight in a real courtyard | **Not claimed.** The demo courtyard is invented | Needs a site visit |
| People find it easy to use | **Not claimed.** Nobody has tested it yet | Needs walkthroughs |

Do not say:

- that the GitHub Pages site runs on AWS;
- that a seat will be warm or comfortable, or that the sky will be clear;
- that a route is accessible. Say it is recorded as step-free in the site data;
- that the demo courtyard is a real place;
- that anything here is medical advice.
