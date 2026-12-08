CREATE DATABASE IF NOT EXISTS menu CHARACTER SET utf8mb4 COLLATE utf8mb4_general_ci;
USE menu;

DROP TABLE IF EXISTS reservation_order;
DROP TABLE IF EXISTS menu_items;

CREATE TABLE menu_items (
    id INT NOT NULL AUTO_INCREMENT COMMENT '菜品ID',
    dish_name VARCHAR(100) NOT NULL COMMENT '菜品名称',
    price DECIMAL(8, 2) NOT NULL COMMENT '价格（元）',
    description TEXT NULL COMMENT '菜品描述',
    category VARCHAR(50) NOT NULL COMMENT '菜品分类',
    spice_level TINYINT NULL DEFAULT 0 COMMENT '辣度：0不辣，1微辣，2中辣，3重辣',
    flavor VARCHAR(100) NULL COMMENT '口味特点',
    main_ingredients TEXT NULL COMMENT '主要食材',
    cooking_method VARCHAR(50) NULL COMMENT '烹饪方法',
    is_vegetarian TINYINT(1) NULL DEFAULT 0 COMMENT '是否素食',
    allergens VARCHAR(200) NULL COMMENT '过敏原',
    is_available TINYINT(1) NULL DEFAULT 1 COMMENT '是否供应',
    is_featured TINYINT(1) NULL DEFAULT 0 COMMENT '是否特色菜',
    created_at TIMESTAMP NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    PRIMARY KEY (id),
    INDEX idx_category (category),
    INDEX idx_is_available (is_available),
    INDEX idx_is_vegetarian (is_vegetarian),
    INDEX idx_price (price),
    INDEX idx_spice_level (spice_level)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

INSERT INTO menu_items
(id, dish_name, price, description, category, spice_level, flavor, main_ingredients, cooking_method, is_vegetarian, allergens, is_available, is_featured)
VALUES
(1, '宫保鸡丁', 28.00, '经典川菜，鸡肉丁配花生米，酸甜微辣，口感丰富', '川菜', 2, '酸甜微辣', '鸡胸肉,花生米,青椒,红椒,葱段', '爆炒', 0, '花生,可能含有麸质', 1, 1),
(2, '麻婆豆腐', 18.00, '四川传统名菜，嫩滑豆腐配麻辣汤汁，下饭神器', '川菜', 3, '麻辣鲜香', '嫩豆腐,牛肉末,豆瓣酱,花椒', '烧炒', 0, '大豆,可能含有麸质', 1, 0),
(3, '清炒时蔬', 15.00, '新鲜时令蔬菜清炒，营养健康，口感清爽', '素食', 0, '清淡爽口', '时令蔬菜,蒜蓉', '清炒', 1, '', 1, 1),
(4, '红烧鲈鱼', 45.00, '新鲜鲈鱼红烧制作，肉质鲜美，营养丰富', '鲁菜', 1, '咸鲜微甜', '鲈鱼,生抽,老抽,冰糖,葱姜', '红烧', 0, '鱼类', 1, 1),
(5, '蒜蓉西兰花', 12.00, '新鲜西兰花配蒜蓉，营养丰富，适合减脂人群', '素食', 0, '蒜香清淡', '西兰花,大蒜,橄榄油', '蒸炒', 1, '无过敏源', 1, 0),
(6, '酸辣土豆丝', 16.00, '土豆丝爽脆，酸辣开胃', '家常菜', 2, '酸辣', '土豆,干辣椒,醋,青椒', '快炒', 1, '无过敏源', 1, 0),
(7, '番茄牛腩', 38.00, '番茄酸甜与牛腩浓香融合，汤汁浓郁', '家常菜', 0, '酸甜咸鲜', '牛腩,番茄,洋葱,姜', '炖煮', 0, '无过敏源', 1, 1),
(8, '香菇青菜', 14.00, '香菇与青菜清炒，口味清淡', '素食', 0, '鲜香清淡', '香菇,青菜,蒜', '清炒', 1, '菌菇', 1, 0);

CREATE TABLE reservation_order (
    id INT AUTO_INCREMENT COMMENT '预订单ID',
    num_people INT NOT NULL COMMENT '客人人数',
    num_children INT NOT NULL DEFAULT 0 COMMENT '儿童人数',
    arrival_time DATETIME NOT NULL COMMENT '到达时间',
    seat_preference VARCHAR(100) NULL COMMENT '座位偏好',
    main_dish_preference VARCHAR(100) NULL COMMENT '主菜偏好',
    other_comments TEXT NULL COMMENT '其他备注',
    created_at TIMESTAMP NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    PRIMARY KEY (id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;