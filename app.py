<<<<<<< HEAD

from flask import Flask

app = Flask(__name__)

@app.route("/")
def welcome():
    return "<h1><center>Welcome to QSoftools</center></h1>"

@app.route("/welcome")
def startupMsg():
    return (
        "<h1><center>Welcome to QSoftools-AI Utilities</center></h1>"
        "<hr>"
    )

if __name__ == "__main__":
    app.run(debug=True)
=======
from flask import Flask
 
app = Flask(__name__)
 
@app.route("/")
def welcome():
    return "<h1><center>welcome to QSoftools</center></h1>"
 
if __name__ == "__main__":
    app.run(debug=True)
>>>>>>> d7f1c67 (Initial commit)
