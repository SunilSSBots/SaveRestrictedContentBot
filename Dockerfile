FROM ssbots/ssbots_heroku:wzgram

WORKDIR /usr/src/app
RUN chmod 777 /usr/src/app

COPY requirements.txt .
RUN rm -rf /usr/local/lib/python*/site-packages/.wh* /usr/local/lib/python*/site-packages/-wh* /usr/local/lib/python*/site-packages/~* && \
    pip3 install --no-cache-dir -r requirements.txt

COPY . .

EXPOSE 8080

CMD ["python3", "bot.py"]
