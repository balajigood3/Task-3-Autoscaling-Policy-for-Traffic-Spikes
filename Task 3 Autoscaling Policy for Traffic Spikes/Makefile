clean:
	python clean_trace.py
check:
	python tools/check_trace.py data/clean_trace.csv
final:
	python simulator/autoscale_sim.py --policy policies/policy-final.json --trace data/clean_trace.csv
