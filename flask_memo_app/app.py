from flask import Flask, render_template, request, jsonify, session, redirect, url_for
import pandas as pd
import random
import os
from datetime import datetime

app = Flask(__name__)
app.secret_key = 'your-secret-key-here'

# 数据文件路径
DATA_DIR = os.path.join(os.path.dirname(__file__), '..', 'src')

# 数据文件配置
DATA_FILES = {
    'city_country': {
        'file': '城市和国家.csv',
        'name': '城市与国家',
        'columns': ['城市', '国家']
    },
    'international_city': {
        'file': '国际城市三字码.csv',
        'name': '国际城市三字码',
        'columns': ['城市名称', '三字码']
    },
    'international_airline': {
        'file': '国际航司二字代码.csv',
        'name': '国际航司二字代码',
        'columns': ['航空公司', '二字码']
    },
    'domestic_city': {
        'file': '国内城市三字代码.csv',
        'name': '国内城市三字代码',
        'columns': ['城市', '三字码']
    },
    'domestic_airline': {
        'file': '国内航司二字代码.csv',
        'name': '国内航司二字代码',
        'columns': ['航空公司', '二字代码', '票号代码']
    },
    'month_week': {
        'file': '月份与星期缩写.csv',
        'name': '月份与星期缩写',
        'columns': ['条目', '缩写']
    }
}

def load_data(category):
    """加载指定类别的数据"""
    file_path = os.path.join(DATA_DIR, DATA_FILES[category]['file'])
    try:
        df = pd.read_csv(file_path, encoding='utf-8', dtype=str)
        return df
    except UnicodeDecodeError:
        df = pd.read_csv(file_path, encoding='gbk', dtype=str)
        return df

@app.route('/')
def index():
    """主页"""
    return render_template('index.html', categories=DATA_FILES)

@app.route('/study/<category>')
def study_mode(category):
    """学习模式"""
    if category not in DATA_FILES:
        return redirect(url_for('index'))
    
    df = load_data(category)
    data = df.to_dict('records')
    
    return render_template('study.html', 
                         category=category, 
                         category_name=DATA_FILES[category]['name'],
                         data=data,
                         columns=DATA_FILES[category]['columns'])

@app.route('/test/<category>/<int:mode>')
def test_mode(category, mode):
    """测试模式"""
    if category not in DATA_FILES:
        return redirect(url_for('index'))
    
    # 清理该类别的旧测试数据
    keys_to_remove = [key for key in session.keys() if key.startswith(f'test_') and f'_{category}_' in key]
    for key in keys_to_remove:
        session.pop(key, None)
    
    df = load_data(category)
    data_length = len(df)
    
    # 创建索引列表而不是完整数据
    indices = list(range(data_length))
    random.shuffle(indices)
    
    # 存储轻量级索引数据到session
    session[f'test_indices_{category}_{mode}'] = indices
    session[f'test_index_{category}_{mode}'] = 0
    session[f'test_score_{category}_{mode}'] = 0
    session[f'test_total_{category}_{mode}'] = len(indices)
    
    return render_template('test.html',
                         category=category,
                         category_name=DATA_FILES[category]['name'],
                         mode=mode,
                         columns=DATA_FILES[category]['columns'],
                         total_questions=len(indices))

@app.route('/get_test_question/<category>/<int:mode>')
def get_test_question(category, mode):
    """获取测试题目"""
    test_indices = session.get(f'test_indices_{category}_{mode}', [])
    current_index = session.get(f'test_index_{category}_{mode}', 0)
    
    if current_index >= len(test_indices):
        return jsonify({'finished': True})
    
    # 根据索引动态加载数据
    row_index = test_indices[current_index]
    df = load_data(category)
    current_item = df.iloc[row_index].to_dict()
    columns = DATA_FILES[category]['columns']
    
    # 根据模式决定显示和隐藏的字段
    question = {}
    
    if category == 'domestic_airline' and len(columns) == 3:
        # 国内航司特殊处理（三列）
        if mode == 1:  # 给第一列，猜第二三列
            question['show'] = {columns[0]: current_item[columns[0]]}
            question['ask'] = [columns[1], columns[2]]
        elif mode == 2:  # 给第二列，猜第一三列
            question['show'] = {columns[1]: current_item[columns[1]]}
            question['ask'] = [columns[0], columns[2]]
        elif mode == 3:  # 给第三列，猜第一二列
            question['show'] = {columns[2]: current_item[columns[2]]}
            question['ask'] = [columns[0], columns[1]]
        elif mode == 4:  # 给第一二列，猜第三列
            question['show'] = {columns[0]: current_item[columns[0]], columns[1]: current_item[columns[1]]}
            question['ask'] = [columns[2]]
        elif mode == 5:  # 给第一三列，猜第二列
            question['show'] = {columns[0]: current_item[columns[0]], columns[2]: current_item[columns[2]]}
            question['ask'] = [columns[1]]
        elif mode == 6:  # 给第二三列，猜第一列
            question['show'] = {columns[1]: current_item[columns[1]], columns[2]: current_item[columns[2]]}
            question['ask'] = [columns[0]]
    else:
        # 普通两列处理
        if mode == 1:  # 正向：给第一列，猜第二列
            question['show'] = {columns[0]: current_item[columns[0]]}
            question['ask'] = [columns[1]]
        elif mode == 2:  # 反向：给第二列，猜第一列
            question['show'] = {columns[1]: current_item[columns[1]]}
            question['ask'] = [columns[0]]
    
    question['answer'] = current_item
    question['question_number'] = current_index + 1
    question['total_questions'] = len(test_indices)
    
    return jsonify(question)

@app.route('/submit_answer/<category>/<int:mode>', methods=['POST'])
def submit_answer(category, mode):
    """提交答案"""
    user_answers = request.json.get('answers', {})
    test_indices = session.get(f'test_indices_{category}_{mode}', [])
    current_index = session.get(f'test_index_{category}_{mode}', 0)
    
    if current_index >= len(test_indices):
        return jsonify({'error': 'Test finished'})
    
    # 根据索引获取正确答案
    row_index = test_indices[current_index]
    df = load_data(category)
    correct_answer = df.iloc[row_index].to_dict()
    
    # 检查答案是否正确
    is_correct = True
    for key, user_value in user_answers.items():
        correct_value = str(correct_answer[key]).strip().lower()
        user_val = str(user_value).strip().lower()
        if user_val != correct_value:
            is_correct = False
            break
    
    # 更新分数
    if is_correct:
        session[f'test_score_{category}_{mode}'] = session.get(f'test_score_{category}_{mode}', 0) + 1
    
    # 更新索引
    session[f'test_index_{category}_{mode}'] = current_index + 1
    
    return jsonify({
        'correct': is_correct,
        'correct_answer': correct_answer,
        'score': session.get(f'test_score_{category}_{mode}', 0),
        'total': session.get(f'test_total_{category}_{mode}', 0)
    })

@app.route('/exam')
def exam_mode():
    """考试模式"""
    # 清理旧的考试数据
    keys_to_remove = [key for key in session.keys() if key.startswith('exam_')]
    for key in keys_to_remove:
        session.pop(key, None)
    
    # 生成题目索引而不是完整数据
    all_question_indices = []
    
    for category, config in DATA_FILES.items():
        df = load_data(category)
        data_length = len(df)
        
        for row_index in range(data_length):
            columns = config['columns']
            
            if category == 'domestic_airline' and len(columns) == 3:
                # 国内航司的6种模式
                for mode in range(1, 7):
                    all_question_indices.append({
                        'category': category,
                        'row_index': row_index,
                        'mode': mode
                    })
            else:
                # 普通的2种模式
                for mode in [1, 2]:
                    all_question_indices.append({
                        'category': category,
                        'row_index': row_index,
                        'mode': mode
                    })
    
    # 随机选择100道题
    if len(all_question_indices) > 100:
        exam_indices = random.sample(all_question_indices, 100)
    else:
        exam_indices = all_question_indices
        # 如果不足100题，可以重复一些题目
        while len(exam_indices) < 100:
            exam_indices.extend(random.sample(all_question_indices, min(100 - len(exam_indices), len(all_question_indices))))
    
    random.shuffle(exam_indices)
    
    # 只存储轻量级的索引数据到session
    session['exam_indices'] = exam_indices
    session['exam_index'] = 0
    session['exam_score'] = 0
    session['exam_start_time'] = datetime.now().isoformat()
    
    return render_template('exam.html', total_questions=len(exam_indices))

@app.route('/get_exam_question')
def get_exam_question():
    """获取考试题目"""
    exam_indices = session.get('exam_indices', [])
    current_index = session.get('exam_index', 0)
    
    if current_index >= len(exam_indices):
        return jsonify({'finished': True})
    
    # 根据索引动态加载数据
    question_index = exam_indices[current_index]
    category = question_index['category']
    row_index = question_index['row_index']
    mode = question_index['mode']
    
    # 动态加载数据
    df = load_data(category)
    item = df.iloc[row_index].to_dict()
    config = DATA_FILES[category]
    columns = config['columns']
    
    # 构建问题
    question = {'category_name': config['name']}
    
    if category == 'domestic_airline' and len(columns) == 3:
        if mode == 1:
            question['show'] = {columns[0]: item[columns[0]]}
            question['ask'] = [columns[1], columns[2]]
        elif mode == 2:
            question['show'] = {columns[1]: item[columns[1]]}
            question['ask'] = [columns[0], columns[2]]
        elif mode == 3:
            question['show'] = {columns[2]: item[columns[2]]}
            question['ask'] = [columns[0], columns[1]]
        elif mode == 4:
            question['show'] = {columns[0]: item[columns[0]], columns[1]: item[columns[1]]}
            question['ask'] = [columns[2]]
        elif mode == 5:
            question['show'] = {columns[0]: item[columns[0]], columns[2]: item[columns[2]]}
            question['ask'] = [columns[1]]
        elif mode == 6:
            question['show'] = {columns[1]: item[columns[1]], columns[2]: item[columns[2]]}
            question['ask'] = [columns[0]]
    else:
        if mode == 1:
            question['show'] = {columns[0]: item[columns[0]]}
            question['ask'] = [columns[1]]
        elif mode == 2:
            question['show'] = {columns[1]: item[columns[1]]}
            question['ask'] = [columns[0]]
    
    question['answer'] = item
    question['question_number'] = current_index + 1
    question['total_questions'] = len(exam_indices)
    
    return jsonify(question)

@app.route('/submit_exam_answer', methods=['POST'])
def submit_exam_answer():
    """提交考试答案"""
    user_answers = request.json.get('answers', {})
    exam_indices = session.get('exam_indices', [])
    current_index = session.get('exam_index', 0)
    
    if current_index >= len(exam_indices):
        return jsonify({'error': 'Exam finished'})
    
    # 根据索引获取正确答案
    question_index = exam_indices[current_index]
    category = question_index['category']
    row_index = question_index['row_index']
    
    # 动态加载正确答案
    df = load_data(category)
    correct_answer = df.iloc[row_index].to_dict()
    
    # 检查答案
    is_correct = True
    for key, user_value in user_answers.items():
        correct_value = str(correct_answer[key]).strip().lower()
        user_val = str(user_value).strip().lower()
        if user_val != correct_value:
            is_correct = False
            break
    
    if is_correct:
        session['exam_score'] = session.get('exam_score', 0) + 1
    
    session['exam_index'] = current_index + 1
    
    # 检查是否完成考试
    if session['exam_index'] >= len(exam_indices):
        end_time = datetime.now()
        start_time = datetime.fromisoformat(session['exam_start_time'])
        duration = (end_time - start_time).total_seconds()
        
        return jsonify({
            'correct': is_correct,
            'correct_answer': correct_answer,
            'score': session.get('exam_score', 0),
            'total': len(exam_indices),
            'finished': True,
            'duration': duration
        })
    
    return jsonify({
        'correct': is_correct,
        'correct_answer': correct_answer,
        'score': session.get('exam_score', 0),
        'total': len(exam_indices)
    })

if __name__ == '__main__':
    app.run(debug=True, host='127.0.0.1', port=5000)
