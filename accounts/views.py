from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.forms import UserCreationForm
from django.contrib.auth import authenticate, login, logout
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.contrib.auth.models import User
from .models import Category, Post, Comment, Follow


def get_following_context(user):
    if user.is_authenticated:
        following_qs = (
            Follow.objects.filter(follower=user)
            .select_related('following')
            .prefetch_related('following__posts')
        )
        following_users = []
        for follow_obj in following_qs:
            followed_user = follow_obj.following
            followed_user.latest_post = followed_user.posts.order_by('-created_at').first()
            following_users.append(followed_user)
        following_ids = {u.id for u in following_users}
    else:
        following_users = []
        following_ids = set()
    return {
        'following_users': following_users,
        'following_ids': following_ids,
    }


def home_view(request):
    categories = Category.objects.all()
    context = {
        'categories': categories,
        **get_following_context(request.user),
    }
    return render(request, 'accounts/home.html', context)


def category_detail_view(request, slug):
    category = get_object_or_404(Category, slug=slug)
    posts = category.posts.all().order_by('-created_at')
    context = {
        'category': category,
        'posts': posts,
        **get_following_context(request.user),
    }
    return render(request, 'accounts/category_detail.html', context)


@login_required
def create_post_view(request, slug):
    category = get_object_or_404(Category, slug=slug)
    if request.method == 'POST':
        title = request.POST.get('title')
        content = request.POST.get('content')
        if title and content:
            Post.objects.create(category=category, title=title, content=content, author=request.user)
            messages.success(request, 'Your post has been created!')
            return redirect('category_detail', slug=category.slug)
    return redirect('category_detail', slug=category.slug)


def post_detail_view(request, pk):
    post = get_object_or_404(Post, pk=pk)
    comments = post.comments.all()

    if request.method == 'POST':
        if not request.user.is_authenticated:
            return redirect('login')
        content = request.POST.get('content', '').strip()
        if content:
            Comment.objects.create(post=post, author=request.user, content=content)
            messages.success(request, 'Your reply has been posted!')
            return redirect('post_detail', pk=post.pk)

    context = {
        'post': post,
        'comments': comments,
        **get_following_context(request.user),
    }
    return render(request, 'accounts/post_detail.html', context)


def register_view(request):
    if request.method == 'POST':
        form = UserCreationForm(request.POST)

        if form.is_valid():
            form.save()
            return redirect('login')
    else:
        form = UserCreationForm()

    return render(request, 'accounts/register.html', {'form': form})


def login_view(request):
    if request.method == 'POST':
        username = request.POST.get('username')
        password = request.POST.get('password')

        user = authenticate(
            request,
            username=username,
            password=password
        )

        if user is not None:
            login(request, user)
            return redirect('home')
        else:
            messages.error(request, 'Invalid username or password.')

    return render(request, 'accounts/login.html')


def logout_view(request):
    if request.method == 'POST':
        logout(request)
        return redirect('home')

    return redirect('home')


@login_required(login_url='login')
def edit_post_view(request, pk):
    post = get_object_or_404(Post, pk=pk, author=request.user)

    if request.method == 'POST':
        title = request.POST.get('title', '').strip()
        content = request.POST.get('content', '').strip()

        if title and content:
            post.title = title
            post.content = content
            post.save()

            messages.success(request, 'Post updated successfully!')
            return redirect('post_detail', pk=post.pk)

        messages.error(request, 'Please fill out both fields.')

    return render(request, 'accounts/edit_post.html', {'post': post})


@login_required(login_url='login')
def delete_post_view(request, pk):
    post = get_object_or_404(
        Post,
        pk=pk,
        author=request.user
    )

    if request.method == 'POST':
        category_slug = post.category.slug
        post.delete()

        messages.success(request, 'Post deleted successfully!')
        return redirect('category_detail', slug=category_slug)

    return render(request, 'accounts/delete_post.html', {'post': post})


@login_required(login_url='login')
def toggle_post_like_view(request, pk):
    post = get_object_or_404(Post, pk=pk)
    if request.method == 'POST':
        if request.user in post.likes.all():
            post.likes.remove(request.user)
        else:
            post.likes.add(request.user)
    return redirect('post_detail', pk=post.pk)


@login_required(login_url='login')
def toggle_comment_like_view(request, pk):
    comment = get_object_or_404(Comment, pk=pk)
    if request.method == 'POST':
        if request.user in comment.likes.all():
            comment.likes.remove(request.user)
        else:
            comment.likes.add(request.user)
    return redirect('post_detail', pk=comment.post.pk)


@login_required(login_url='login')
def toggle_follow_view(request, username):
    target_user = get_object_or_404(User, username=username)
    if request.method == 'POST' and target_user != request.user:
        follow_obj = Follow.objects.filter(follower=request.user, following=target_user).first()
        if follow_obj:
            follow_obj.delete()
        else:
            Follow.objects.create(follower=request.user, following=target_user)
    next_url = request.POST.get('next') or request.META.get('HTTP_REFERER') or 'home'
    return redirect(next_url)