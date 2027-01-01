import subprocess

from flask import Flask, request

app = Flask(__name__)


@app.get("/ping")
def ping():
    return subprocess.check_output("ping " + request.args["host"], shell=True)
