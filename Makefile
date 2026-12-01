.PHONY: install demo test audit clean
install:
	pip install -r requirements.txt
demo:            ## generate + verify + report (300 samples, ~75 s on CPU)
	python -m vtf run --n 300 --seed 42 --out out
test:
	python -m unittest discover -s tests -v
audit:           ## re-verify every saved image from pixels
	python -m vtf verify --data out
clean:
	rm -rf out
