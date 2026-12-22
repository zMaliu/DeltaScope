"""Seed learning resources, sample forum posts and knowledge nodes.

Revision ID: 0002_seed_content
Revises: 0001_initial_schema
Create Date: 2026-12-22

"""

from alembic import op

revision = "0002_seed_content"
down_revision = "0001_initial_schema"
branch_labels = None
depends_on = None


def upgrade() -> None:
    statements = [
        """
        INSERT INTO learning_resources (category, course, title, summary, content, status, sort_order)
        SELECT 'course', '数学分析', '数学分析章节笔记', '沉淀学院课程配套资料、重点概念与复习提纲。', '资源库首批框架内容，后续由教师/助教/学生共建。', 'planning', 10
        WHERE NOT EXISTS (SELECT 1 FROM learning_resources WHERE title = '数学分析章节笔记')
        """,
        """
        INSERT INTO learning_resources (category, course, title, summary, content, status, sort_order)
        SELECT 'solution', '每周一题', '每周一题优秀解法', '收录高质量解法、典型错误与老师点评。', '用于承接每周一题活动沉淀。', 'planning', 20
        WHERE NOT EXISTS (SELECT 1 FROM learning_resources WHERE title = '每周一题优秀解法')
        """,
        """
        INSERT INTO learning_resources (category, course, title, summary, content, status, sort_order)
        SELECT 'exam', '考研数学', '考研数学可视化专题', '规划专题课程、题包和阶段训练。', '可视化专题将在后续版本接入。', 'planning', 30
        WHERE NOT EXISTS (SELECT 1 FROM learning_resources WHERE title = '考研数学可视化专题')
        """,
        """
        INSERT INTO forum_posts (channel, course, title, content, status)
        SELECT 'qa', '数学分析', '一致连续证明里有限覆盖怎么理解？', '示例帖：用于展示提问答疑区的内容形态，真实发帖将在后续开放。', 'published'
        WHERE NOT EXISTS (SELECT 1 FROM forum_posts WHERE title = '一致连续证明里有限覆盖怎么理解？')
        """,
        """
        INSERT INTO forum_posts (channel, course, title, content, status)
        SELECT 'share', '高等代数', '相似矩阵与线性变换视角整理', '示例帖：用于展示经验分享区的内容形态，后续可沉淀为资源库资料。', 'published'
        WHERE NOT EXISTS (SELECT 1 FROM forum_posts WHERE title = '相似矩阵与线性变换视角整理')
        """,
        """
        INSERT INTO knowledge_nodes (course, name, description, difficulty, sort_order, status)
        SELECT '数学分析', '极限初探', '理解极限定义、数列极限与函数极限。', 1, 10, 'available'
        WHERE NOT EXISTS (SELECT 1 FROM knowledge_nodes WHERE name = '极限初探')
        """,
        """
        INSERT INTO knowledge_nodes (course, name, description, difficulty, sort_order, status)
        SELECT '数学分析', '导数利刃', '掌握导数定义、几何意义与常见求导法则。', 2, 20, 'planning'
        WHERE NOT EXISTS (SELECT 1 FROM knowledge_nodes WHERE name = '导数利刃')
        """,
        """
        INSERT INTO knowledge_nodes (course, name, description, difficulty, sort_order, status)
        SELECT '数学分析', '积分领地', '建立积分累加、面积与反常积分的直观理解。', 2, 30, 'planning'
        WHERE NOT EXISTS (SELECT 1 FROM knowledge_nodes WHERE name = '积分领地')
        """,
        """
        INSERT INTO knowledge_nodes (course, name, description, difficulty, sort_order, status)
        SELECT '数学分析', '泰勒迷宫', '理解局部近似、余项估计与级数展开。', 3, 40, 'planning'
        WHERE NOT EXISTS (SELECT 1 FROM knowledge_nodes WHERE name = '泰勒迷宫')
        """,
        """
        INSERT INTO knowledge_nodes (course, name, description, difficulty, sort_order, status)
        SELECT '高等代数', '线性空间', '从向量空间、基、维数理解线性结构。', 2, 50, 'planning'
        WHERE NOT EXISTS (SELECT 1 FROM knowledge_nodes WHERE name = '线性空间')
        """,
    ]
    for statement in statements:
        op.execute(statement)


def downgrade() -> None:
    op.execute(
        "DELETE FROM learning_resources WHERE title IN ('数学分析章节笔记', '每周一题优秀解法', '考研数学可视化专题')"
    )
    op.execute(
        "DELETE FROM forum_posts WHERE title IN ('一致连续证明里有限覆盖怎么理解？', '相似矩阵与线性变换视角整理')"
    )
    op.execute(
        "DELETE FROM knowledge_nodes WHERE name IN ('极限初探', '导数利刃', '积分领地', '泰勒迷宫', '线性空间')"
    )
