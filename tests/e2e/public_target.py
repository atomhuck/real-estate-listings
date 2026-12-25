from os import environ
PROJ='krasnodar-spring-demo'
PORT=int(environ.get('APP_PORT','18625'))
assert 18400<=PORT<=18699
FILE='compose.yaml'
HOST='127.0.0.1:'+str(PORT)
BASE='http://'+HOST
