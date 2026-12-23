from flask import Flask
app=Flask(__name__)

@app.route('/welcome')

def startupMsg():
    return "<h1><center>Welcome to QSofTools Ai-utilities</center></h1>"
if __name__ == '__main__':
    app.run(debug=True)