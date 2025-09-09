from flask import (
    Blueprint, flash, g, redirect, render_template, request, url_for
)
from werkzeug.exceptions import abort
from flaskr.auth import login_required
from flaskr.db import get_db

bp = Blueprint('categories', __name__, url_prefix='/categories')

@bp.route('/')
def index():
    categories = get_db().execute(
        'SELECT c.*, COUNT(p.id) as product_count '
        'FROM category c LEFT JOIN product p ON c.id = p.category_id '
        'GROUP BY c.id ORDER BY c.created_at DESC'
    ).fetchall()
    return render_template('categories/index.html', categories=categories)

@bp.route('/create', methods=('GET', 'POST'))
@login_required
def create():
    if request.method == 'POST':
        name = request.form['name']
        description = request.form['description']
        error = None

        if not name:
            error = 'Name is required.'

        if error is not None:
            flash(error)
        else:
            db = get_db()
            db.execute(
                'INSERT INTO category (name, description) VALUES (?, ?)',
                (name, description)
            )
            db.commit()
            return redirect(url_for('categories.index'))

    return render_template('categories/create.html')

@bp.route('/<int:id>/update', methods=('GET', 'POST'))
@login_required
def update(id):
    category = get_db().execute(
        'SELECT * FROM category WHERE id = ?',
        (id,)
    ).fetchone()

    if category is None:
        abort(404, f"Category id {id} doesn't exist.")

    if request.method == 'POST':
        name = request.form['name']
        description = request.form['description']
        error = None

        if not name:
            error = 'Name is required.'

        if error is not None:
            flash(error)
        else:
            db = get_db()
            db.execute(
                'UPDATE category SET name = ?, description = ? WHERE id = ?',
                (name, description, id)
            )
            db.commit()
            return redirect(url_for('categories.index'))

    return render_template('categories/update.html', category=category)

@bp.route('/<int:id>/delete', methods=('POST',))
@login_required
def delete(id):
    db = get_db()
    db.execute('DELETE FROM category WHERE id = ?', (id,))
    db.commit()
    return redirect(url_for('categories.index'))

@bp.route('/<int:id>')
def view(id):
    category = get_db().execute(
        'SELECT * FROM category WHERE id = ?',
        (id,)
    ).fetchone()
    
    if category is None:
        abort(404, f"Category id {id} doesn't exist.")
        
    products = get_db().execute(
        'SELECT p.*, AVG(r.rating) as avg_rating, COUNT(r.id) as review_count '
        'FROM product p LEFT JOIN review r ON p.id = r.product_id '
        'WHERE p.category_id = ? GROUP BY p.id',
        (id,)
    ).fetchall()
    
    return render_template('categories/view.html', category=category, products=products) 