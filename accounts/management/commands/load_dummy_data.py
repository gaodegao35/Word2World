from django.core.management.base import BaseCommand
from django.contrib.auth.models import User
from django.urls import reverse
from accounts.models import Profile, Follow, Notification
from community.models import Post, Comment, PostLike
from chat.models import DirectMessage


class Command(BaseCommand):
    help = 'Load dummy users, posts, follows, notifications, and messages.'

    def handle(self, *args, **options):
        # Create users
        users_data = [
            ('alice', 'alice@test.com', 'Alice', 'Hi, I love learning 中文!', 'en', 'zh,ja'),
            ('bob', 'bob@test.com', 'Bob', 'Native Spanish speaker, learning English.', 'es', 'en'),
            ('carol', 'carol@test.com', 'Carol', '日本語を勉強しています。', 'en', 'ja'),
            ('dave', 'dave@test.com', 'Dave', 'Polyglot wannabe.', 'en', 'zh,es,fr'),
        ]
        created_users = []
        for username, email, nickname, bio, native, learning in users_data:
            user, created = User.objects.get_or_create(
                username=username,
                defaults={'email': email}
            )
            if created:
                user.set_password('testpass123')
                user.save()
            prof, _ = Profile.objects.get_or_create(user=user, defaults={'nickname': nickname, 'bio': bio, 'native_lang': native, 'learning_langs': learning})
            if not created:
                prof.nickname = nickname
                prof.bio = bio
                prof.native_lang = native
                prof.learning_langs = learning
                prof.save()
            created_users.append(user)

        # Ensure we have at least one user for current user to interact with
        if not User.objects.filter(username='alice').exists():
            u = User.objects.create_user('alice', 'alice@test.com', 'testpass123')
            Profile.objects.get_or_create(user=u, defaults={'nickname': 'Alice', 'bio': 'Hi!', 'native_lang': 'en', 'learning_langs': 'zh'})
            created_users.append(u)

        # Follows: alice follows bob, carol; bob follows alice
        alice = User.objects.filter(username='alice').first()
        bob = User.objects.filter(username='bob').first()
        carol = User.objects.filter(username='carol').first()
        if alice and bob:
            Follow.objects.get_or_create(follower=alice, following=bob)
        if alice and carol:
            Follow.objects.get_or_create(follower=alice, following=carol)
        if bob and alice:
            Follow.objects.get_or_create(follower=bob, following=alice)

        # Posts (from various users)
        post_bodies = [
            ('alice', 'Just had my first conversation in 中文 today! 很高兴。', 'en'),
            ('bob', '¿Alguien quiere practicar español? I can help with English!', 'es'),
            ('carol', 'Looking for a Japanese study buddy. よろしく！', 'en'),
            ('alice', 'The best way to learn is to speak. Try W2W random match!', 'en'),
            ('dave', '多语言学习中。Learning zh, es, fr. Message me!', 'zh'),
        ]
        for username, content, lang in post_bodies:
            u = User.objects.filter(username=username).first()
            if u and not Post.objects.filter(author=u, content=content).exists():
                post = Post.objects.create(author=u, content=content, language=lang)
                if bob and post.author != bob:
                    PostLike.objects.get_or_create(post=post, user=bob)
                if alice and post.author != alice:
                    PostLike.objects.get_or_create(post=post, user=alice)

        # Comments
        for post in Post.objects.all()[:3]:
            if alice and post.author != alice:
                if not Comment.objects.filter(post=post, author=alice).exists():
                    Comment.objects.create(post=post, author=alice, content='Great post!')

        # Notifications
        if alice:
            if bob and not Notification.objects.filter(user=alice, text__icontains='Bob').exists():
                Notification.objects.create(user=alice, kind='follow', text='Bob started following you.', link=reverse('user_profile', args=[bob.id]))
            Notification.objects.get_or_create(user=alice, kind='like', text='Someone liked your post.', defaults={'link': reverse('feed')})

        # DMs
        if alice and bob:
            if not DirectMessage.objects.filter(sender=alice, receiver=bob).exists():
                DirectMessage.objects.create(sender=alice, receiver=bob, content='Hey Bob, want to practice later?')
                DirectMessage.objects.create(sender=bob, receiver=alice, content='Sure! Let\'s do a 15 min session.')

        self.stdout.write(self.style.SUCCESS('Dummy data loaded. Login with alice / testpass123 (or register a new user).'))
