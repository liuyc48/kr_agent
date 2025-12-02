from datetime import datetime
import threading
from flask import Flask, request, send_file
import json
import requests

import os

knowledge_map = {
    'mvp': '2704d125-83f7-4da4-aecc-aa6c9e0a99fe',
    'rels': 'b88ca99d-14a5-4ca3-8ba4-c8ebdd54c668',
    'emc': 'f92a3659-18a7-4d63-b388-ca82bd821883',
    'sa': '2a820072-d137-42be-aa98-89914ef9b24b'
}

host = 'http://10.110.129.52:8088/v1'

headers = {'Authorization': 'Bearer dataset-BjxAqbhivoyCmdjVNdqejtPz',
'Content-Type': 'application/json'}
app = Flask(__name__)

dataset = {}

@app.route('/dataset_initialize', methods=["POST"])
def dataset_init():
    uid = request.form.get('uid')
    # print(uid)
    global dataset
    dataset[uid] = {'mvp': [],'rels': [], 'sa': [], 'emc': [], 'timestamp': datetime.now()}
    return "Initialized", 200

@app.route('/retrive_knowledge', methods=["POST"])
def retrive():
    global dataset
    uid = request.form.get('uid')
    # print(uid)
    knowledge_name = request.form.get('kn')
    query = request.form.get('kw')
    top_k = int(request.form.get('tk'))
    score_thr1shold = float(request.form.get('st')) if request.form.get('st') else 0.0

    knowledge_host = f"{host}/datasets/{knowledge_map[knowledge_name]}/retrieve"

    payload = {
        "knowledge_id": knowledge_map[knowledge_name],
        "query": query,
        "retrieval_setting":{
            "top_k": top_k,
            "score_thr1shold": score_thr1shold
        }
    }
    response = requests.post(knowledge_host, headers=headers, json=payload)
    
    contents = []

    records = response.json()['records']

    for record in records:
        s = record['segment']['content']
        # Try direct parse first. If that fails, attempt common fixes for malformed
        # content (missing leading quote / braces, unescaped newlines/tabs). If all
        # attempts fail, return the raw string inside a dict so the caller still
        # receives the data.
        try:
            content = json.loads(s)
        except json.JSONDecodeError:
            st = s
            st_stripped = st.strip()
            # If it doesn't already look like an object, try adding a leading
            # quote (for the first key) and surrounding braces.
            if not st_stripped.startswith('{'):
                if not st_stripped.startswith('"'):
                    st = '"' + st
                st = '{' + st + '}'

            try:
                content = json.loads(st)
            except json.JSONDecodeError:
                # Escape raw newlines/tabs and try again
                fixed = st.replace('\n', '\\n').replace('\t', '\\t').replace('";"', '","')
                try:
                    content = json.loads(fixed)
                except Exception as e:
                    print('Failed to parse record content, returning raw string. Error:', e)
                    content = {'_raw': s}

        contents.append(content)
        dataset[uid][knowledge_name].append(content)

    result = json.dumps(contents)
       
    return result


@app.route('/get_data', methods=["POST"])
def get_data():
    uid = request.form.get('uid')
    # print(uid)
    knowledge_name = request.form.get('kn')

    if knowledge_name not in ['mvp', 'rels', 'sa', 'emc']:
        return "Invalid knowledge name"
    global dataset
    result = json.dumps(dataset[uid][knowledge_name])
    return result


def watchdog():
    global dataset
    now = datetime.now()
    to_delete = []
    for uid, data in dataset.items():
        if (now - data['timestamp']).total_seconds() > 1800:  # 1 hour
            to_delete.append(uid)
    for uid in to_delete:
        del dataset[uid]


if __name__ == '__main__':
    threading.Timer(600, watchdog).start()  # Run every 10 minutes
    app.run(host='0.0.0.0', port=5012, debug=True)