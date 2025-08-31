import json
import pandas as pd
import os
import logging
import time
from datetime import timedelta, datetime
from prometheus_api_client.utils import parse_datetime
from prometheus_api_client import PrometheusConnect, MetricRangeDataFrame
import urllib3
from flask import Flask
from jproperties import Properties

urllib3.disable_warnings()
import os

# base directory of this script
BASE_DIR        = os.path.dirname(os.path.realpath(__file__))

PROPERTIES_FILE = os.getenv(
    "PROPERTIES_FILE",
    os.path.join(BASE_DIR,"./metrics.properties")
)

# ——— CONFIGURATION ———
# Where to write CSVs on your *local* machine:
STORAGEPATH = os.getenv("STORAGEPATH", "./metrics_output")
# Your forwarded Prometheus endpoint:
PROMETHEUS = os.getenv("PROMETHEUS", " http://localhost:32119")
# metrics.properties should live next to this script
# PROPERTIES_FILE = os.getenv("PROPERTIES_FILE", "./metrics.properties")
# time window:
START_TIME = parse_datetime("1d")
END_TIME   = parse_datetime("now")
CHUNK_SIZE = timedelta(days=1)
# ————————————————————

# ensure output directory exists
os.makedirs(STORAGEPATH, exist_ok=True)

# load which metrics to pull
configs = Properties()
def load_properties(path):
    with open(path, 'rb') as cfg:
        configs.load(cfg)
    return configs.get("metrics").data.split(',')

metrics_list = load_properties(PROPERTIES_FILE)

# connect to Prometheus
prom = PrometheusConnect(url=PROMETHEUS, disable_ssl=True)

def download_and_save(metric, client, start, end, chunk):
    data = client.get_metric_range_data(
        metric,
        start_time=start,
        end_time=end,
        chunk_size=chunk
    )
    if not data:
        logging.warning(f"{metric} returned no data; skipping")
        return
    try:
        df = MetricRangeDataFrame(data)
        df.index = pd.to_datetime(df.index, unit="s")
        # sanitize filename: replace braces, commas, colons
        safe_metric = metric.replace('{','_').replace('}','').replace(',','_').replace('=','-')
        filename = os.path.join(
            STORAGEPATH,
            f"{safe_metric}_{datetime.utcnow().strftime('%Y%m%dT%H%M%SZ')}.csv"
        )
        df.to_csv(filename)
        print(f"→ saved {metric} to {filename}")
    except Exception as e:
        logging.warning(f"Failed to save {metric}: {e}")

# pull each metric
if __name__ == "__main__":
    for m in metrics_list:
        print(f"Fetching and saving: {m}")
        download_and_save(m, prom, START_TIME, END_TIME, CHUNK_SIZE)

    # if you want a simple health endpoint
    app = Flask(__name__)
    @app.route("/")
    def healthcheck():
        ok = prom.check_prometheus_connection()
        return f"Prometheus reachable: {ok}"
    # you can run: flask run --host=0.0.0.0
