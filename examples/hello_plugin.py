def setup(api):
    def hello(event):
        api.send(api.settings.get('greeting', 'Hello') + ', ' + event['user'] + '!')
    api.command('!pluginhello', hello, cooldown=15)
    api.on('follow', lambda event: api.log('Follower event received'))
