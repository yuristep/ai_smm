from flask import Blueprint, render_template, request, flash, session, redirect, url_for
from app.models import User
from app import db
from generators.text_gen import PostGenerator
from generators.image_gen import ImageGenerator
from social_publishers.vk_publisher import VKPublisher
from social_stats.vk_stats import VKStats
from config.settings import get_settings
from exceptions import OpenAIError, VKAPIError, ValidationError, ConfigurationError
from utils.logger import get_logger

logger = get_logger(__name__)


smm_bp = Blueprint('smm', __name__)


@smm_bp.route('/dashboard')
def dashboard():
    if 'user_id' not in session:
        return redirect(url_for('auth.login'))
    return render_template('dashboard.html')


@smm_bp.route('/settings', methods=['GET', 'POST'])
def settings():
    if 'user_id' not in session:
        return redirect(url_for('auth.login'))

    user = User.query.get(session['user_id'])

    if request.method == 'POST':
        try:
            vk_api_id = request.form.get('vk_api_id', '').strip()
            vk_group_id = request.form.get('vk_group_id', '').strip()
            
            # Валидация
            if vk_api_id:
                if len(vk_api_id) < 10:
                    flash('VK API ID должен быть не менее 10 символов', 'danger')
                    return render_template('settings.html', user=user)
                user.vk_api_id = vk_api_id
            
            if vk_group_id:
                try:
                    # Проверяем, что это число
                    int(vk_group_id)
                    user.vk_group_id = vk_group_id
                except ValueError:
                    flash('VK Group ID должен быть числом', 'danger')
                    return render_template('settings.html', user=user)
            
            db.session.commit()
            flash('Settings saved!', 'success')
            logger.info(f"User {user.username} updated settings")
        except Exception as e:
            logger.error(f"Error saving settings: {e}", exc_info=True)
            flash('Error saving settings', 'danger')

    return render_template('settings.html', user=user)


@smm_bp.route('/post-generator', methods=['GET', 'POST'])
def post_generator():
    if 'user_id' not in session:
        return redirect(url_for('auth.login'))

    user = User.query.get(session['user_id'])

    if request.method == 'POST':
        try:
            # Получаем настройки
            settings = get_settings()
            
            # Валидация входных данных
            tone = request.form.get('tone', '').strip()
            topic = request.form.get('topic', '').strip()
            
            if not tone or not topic:
                flash('Tone and Topic are required', 'danger')
                return render_template('post_generator.html')
            
            generate_image = 'generate_image' in request.form
            auto_post = 'auto_post' in request.form

            # Генерация поста
            logger.info(f"User {user.username} generating post: topic={topic[:50]}..., tone={tone}")
            post_gen = PostGenerator(settings.openai_key, tone, topic)
            post_content = post_gen.generate_post()

            image_url = None
            if generate_image:
                try:
                    logger.info(f"User {user.username} generating image description")
                    image_gen = ImageGenerator(settings.openai_key)
                    image_prompt = post_gen.generate_post_image_description()
                    logger.info(f"User {user.username} generating image")
                    image_url = image_gen.generate_image(image_prompt)
                except OpenAIError as e:
                    logger.error(f"Error generating image: {e}")
                    flash(f'Error generating image: {str(e)}', 'warning')
                    # Продолжаем без изображения

            if auto_post:
                # Проверка настроек VK
                if not user.vk_api_id or not user.vk_group_id:
                    flash('Please configure VK API settings first', 'warning')
                    return render_template('post_generator.html', post_content=post_content, image_url=image_url)
                
                try:
                    logger.info(f"User {user.username} publishing post to VK")
                    vk_publisher = VKPublisher(user.vk_api_id, user.vk_group_id)
                    vk_publisher.publish_post(post_content, image_url)
                    flash('Post published to VK successfully!', 'success')
                    logger.info(f"User {user.username} successfully published post")
                except (VKAPIError, ValidationError) as e:
                    logger.error(f"Error publishing to VK: {e}")
                    flash(f'Error publishing to VK: {str(e)}', 'danger')

            return render_template('post_generator.html', post_content=post_content, image_url=image_url)
            
        except OpenAIError as e:
            logger.error(f"OpenAI error: {e}")
            flash(f'Error generating post: {str(e)}', 'danger')
        except ConfigurationError as e:
            logger.error(f"Configuration error: {e}")
            flash(f'Configuration error: {str(e)}', 'danger')
        except Exception as e:
            logger.error(f"Unexpected error: {e}", exc_info=True)
            flash(f'Unexpected error: {str(e)}', 'danger')

    return render_template('post_generator.html')


@smm_bp.route('/vk-stats', methods=['GET'])
def vk_stats():
    if 'user_id' not in session:
        return redirect(url_for('auth.login'))

    user = User.query.get(session['user_id'])

    # Проверка настроек VK
    if not user.vk_api_id or not user.vk_group_id:
        flash('Please configure VK API settings first', 'warning')
        return redirect(url_for('smm.settings'))

    try:
        logger.info(f"User {user.username} requesting VK stats")
        vk_stats_obj = VKStats(user.vk_api_id, int(user.vk_group_id))
        
        # Получаем количество подписчиков
        followers_count = vk_stats_obj.get_followers()
        
        # Получаем статистику по постам (последние 20 постов)
        posts_stats = vk_stats_obj.get_posts_stats(count=20, offset=0)
        
        # Добавляем вовлеченность для каждого поста
        for post in posts_stats:
            views = post.get('views', 0)
            likes = post.get('likes', 0)
            reposts = post.get('reposts', 0)
            comments = post.get('comments', 0)
            if views > 0:
                engagement = ((likes + reposts + comments) / views * 100)
                post['engagement'] = round(engagement, 2)
            else:
                post['engagement'] = 0.0
        
        # Подсчитываем общую статистику
        total_likes = sum(post.get('likes', 0) for post in posts_stats)
        total_comments = sum(post.get('comments', 0) for post in posts_stats)
        total_reposts = sum(post.get('reposts', 0) for post in posts_stats)
        total_views = sum(post.get('views', 0) for post in posts_stats)
        
        # Средние показатели
        avg_likes = total_likes / len(posts_stats) if posts_stats else 0
        avg_comments = total_comments / len(posts_stats) if posts_stats else 0
        avg_reposts = total_reposts / len(posts_stats) if posts_stats else 0
        avg_views = total_views / len(posts_stats) if posts_stats else 0
        
        # Вовлеченность (engagement rate)
        engagement_rate = ((total_likes + total_comments + total_reposts) / total_views * 100) if total_views > 0 else 0

        stats = {
            "Подписчики": followers_count,
            "Всего постов": len(posts_stats),
            "Всего просмотров": total_views,
            "Всего лайков": total_likes,
            "Всего комментариев": total_comments,
            "Всего репостов": total_reposts,
            "Среднее просмотров на пост": f"{avg_views:.1f}",
            "Среднее лайков на пост": f"{avg_likes:.1f}",
            "Среднее комментариев на пост": f"{avg_comments:.1f}",
            "Среднее репостов на пост": f"{avg_reposts:.1f}",
            "Вовлеченность": f"{engagement_rate:.2f}%"
        }

        return render_template('vk_stats.html', stats=stats, posts_stats=posts_stats)
    except (VKAPIError, ValidationError) as e:
        logger.error(f"Error getting VK stats: {e}")
        flash(f'Error getting VK stats: {str(e)}', 'danger')
        return redirect(url_for('smm.dashboard'))
    except Exception as e:
        logger.error(f"Unexpected error getting VK stats: {e}", exc_info=True)
        flash(f'Unexpected error: {str(e)}', 'danger')
        return redirect(url_for('smm.dashboard'))