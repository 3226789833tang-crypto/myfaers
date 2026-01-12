# config.py
# -*- coding: utf-8 -*-
"""
FDA不良反应信号挖掘系统配置文件
Configuration file for FDA Adverse Event Signal Detection System

@author: tangjinlong
@date: 2025
"""

import os
from pathlib import Path
from urllib.parse import quote_plus

# ============================================================================
# 基础路径配置 / Base Path Configuration
# ============================================================================

# 项目根目录
PROJECT_ROOT = Path(__file__).parent.absolute()

# 输出文件目录
OUTPUT_DIR = PROJECT_ROOT / "output"
OUTPUT_DIR.mkdir(exist_ok=True)

# 临时文件目录
TEMP_DIR = PROJECT_ROOT / "temp"
TEMP_DIR.mkdir(exist_ok=True)


# ============================================================================
# 数据库配置 / Database Configuration
# ============================================================================

class MySQLConfig:
    """MySQL数据库配置（FAERS数据）"""
    HOST = os.getenv('FAERS_DB_HOST', 'localhost')
    PORT = int(os.getenv('FAERS_DB_PORT', '3306'))
    USER = os.getenv('FAERS_DB_USER', 'root')
    PASSWORD = os.getenv('FAERS_DB_PASSWORD', '123456')  
    DATABASE = os.getenv('FAERS_DB_NAME', 'fda data')
    CHARSET = "utf8mb4"
    
    # SQLAlchemy连接字符串
    @classmethod
    def get_connection_string(cls):
        # 对密码进行URL编码，处理特殊字符如 @ # ? 等
        encoded_password = quote_plus(cls.PASSWORD)
        return (
            f"mysql+pymysql://{cls.USER}:{encoded_password}@"
            f"{cls.HOST}:{cls.PORT}/{cls.DATABASE}?charset={cls.CHARSET}"
        )
    
    # PyMySQL连接参数
    @classmethod
    def get_pymysql_params(cls):
        return {
            "host": cls.HOST,
            "port": cls.PORT,
            "user": cls.USER,
            "password": cls.PASSWORD,
            "database": cls.DATABASE,
        }


class SQLiteConfig:
    """SQLite数据库配置（MedDRA医学术语词典）"""
    # MedDRA数据库文件名
    MEDDRA_DB_FILE = "Meddra26.0.db"
    
    # 完整路径
    @classmethod
    def get_db_path(cls):
        return PROJECT_ROOT / cls.MEDDRA_DB_FILE


# ============================================================================
# 日期范围配置 / Date Range Configuration
# ============================================================================

class DateConfig:
    """日期相关配置"""
    # 默认起始日期（数据最早日期）
    DEFAULT_START_DATE = "0001-01-01"
    
    # 默认结束日期（数据最晚日期）
    DEFAULT_END_DATE = "2050-06-30"
    
    # 日期格式
    DATE_FORMAT = "%Y-%m-%d"
    
    # 时间戳格式（用于文件名）
    TIMESTAMP_FORMAT = "%m%d%H%M"
    TIMESTAMP_FORMAT_FULL = "%Y%m%d%H%M%S"
    
    @classmethod
    def get_default_date_range(cls):
        return [cls.DEFAULT_START_DATE, cls.DEFAULT_END_DATE]


# ============================================================================
# 年龄配置 / Age Configuration
# ============================================================================

class AgeConfig:
    """年龄相关配置"""
    # 年龄组代码
    AGE_GROUPS = {
        "N": "新生儿 (Neonate)",      # 0-27 days
        "I": "婴儿 (Infant)",          # 28 days - 23 months
        "C": "儿童 (Child)",           # 2-11 years
        "T": "青少年 (Teenager)",      # 12-17 years
        "A": "成人 (Adult)",           # 18-64 years
        "E": "老年人 (Elderly)",       # 65+ years
    }
    
    # 默认分析年龄组
    DEFAULT_AGE_GROUP = "E"
    
    # 年龄单位权重（基准单位：小时）
    AGE_UNIT_WEIGHTS = {
        "HR": 1,              # 小时
        "DY": 24,             # 天
        "WK": 24 * 7,         # 周
        "MON": 24 * 30,       # 月
        "YR": 24 * 30 * 12,   # 年
        "DEC": 24 * 30 * 12 * 10,  # 十年
    }
    
    # 年龄边界值（用于缺失值填充）
    AGE_LOWER_BOUND = 0
    AGE_UPPER_BOUND = 200


# ============================================================================
# 地区配置 / Region Configuration
# ============================================================================

class RegionConfig:
    """地区相关配置"""
    # 默认分析地区
    DEFAULT_REGION = "CN"
    
    # 常用国家/地区代码映射
    REGION_CODES = {
        "CN": "中国",
        "US": "美国",
        "JP": "日本",
        "DE": "德国",
        "FR": "法国",
        "GB": "英国",
        "CA": "加拿大",
        "AU": "澳大利亚",
        "KR": "韩国",
        "IT": "意大利",
    }


# ============================================================================
# 性别配置 / Sex Configuration
# ============================================================================

class SexConfig:
    """性别相关配置"""
    SEX_CODES = {
        "F": "女",
        "M": "男",
    }
    
    SEX_CODES_REVERSE = {
        "女": "F",
        "男": "M",
    }


# ============================================================================
# 药物角色配置 / Drug Role Configuration
# ============================================================================

class DrugRoleConfig:
    """药物角色代码配置"""
    ROLE_CODES = {
        "PS": "主要嫌疑药物 (Primary Suspect)",
        "SS": "次要嫌疑药物 (Secondary Suspect)",
        "C": "伴随用药 (Concomitant)",
        "I": "相互作用药物 (Interacting)",
    }
    
    # 默认分析的药物角色
    DEFAULT_ROLE = "PS"


# ============================================================================
# 不良反应结果配置 / Outcome Configuration
# ============================================================================

class OutcomeConfig:
    """不良反应结果代码配置"""
    OUTCOME_CODES = {
        "DE": "死亡 (Death)",
        "LT": "危及生命 (Life-Threatening)",
        "HO": "住院 (Hospitalization)",
        "DS": "残疾 (Disability)",
        "CA": "先天异常 (Congenital Anomaly)",
        "RI": "需要干预 (Required Intervention)",
        "OT": "其他严重 (Other Serious)",
    }


# ============================================================================
# 信号检测算法配置 / Signal Detection Algorithm Configuration
# ============================================================================

class AlgorithmConfig:
    """信号检测算法参数配置"""
    
    # ========== ROR (Reporting Odds Ratio) ==========
    class ROR:
        # 最小报告数阈值
        MIN_REPORT_COUNT = 3
        # 置信区间
        CONFIDENCE_LEVEL = 0.95
        Z_SCORE = 1.96  # 对应95%置信区间
        # 信号生成条件：CI下限 > 1
        CI_LOWER_THRESHOLD = 1
    
    # ========== PRR (Proportional Reporting Ratio) ==========
    class PRR:
        # 最小报告数阈值
        MIN_REPORT_COUNT = 3
        # PRR阈值
        PRR_THRESHOLD = 2
        # 卡方值阈值
        CHI_SQUARE_THRESHOLD = 4
    
    # ========== BCPNN (Bayesian Confidence Propagation Neural Network) ==========
    class BCPNN:
        # 最小报告数阈值
        MIN_REPORT_COUNT = 3
        # 先验参数
        ALPHA_1 = 1
        BETA_1 = 1
        ALPHA = 2
        BETA = 2
        GAMMA_11 = 1
        # IC-2SD阈值
        IC_THRESHOLD = 0
    
    # ========== Yule's Q ==========
    class YulesQ:
        # 最小报告数阈值
        MIN_REPORT_COUNT = 3
        # 置信区间
        CONFIDENCE_LEVEL = 0.95
        Z_SCORE = 1.96
        # CI下限阈值
        CI_LOWER_THRESHOLD = 0
    
    # ========== Poisson ==========
    class Poisson:
        # 显著性水平
        SIGNIFICANCE_LEVEL = 0.05
    
    # ========== Chi-Square ==========
    class ChiSquare:
        # 临界值（自由度=1, α=0.05）
        CRITICAL_VALUE = 3.841
    
    # ========== 差异化信号（性别/年龄/地区）==========
    class Differential:
        # 最小报告数阈值
        MIN_COUNT_A = 5
        MIN_COUNT_C = 5
        MIN_TOTAL_COUNT = 50  # a + c
        # log2(ROR)阈值
        LOG2_ROR_THRESHOLD = 1  # |log2(ROR)| > 1


# ============================================================================
# 输出列名配置 / Output Column Names Configuration
# ============================================================================

class ColumnConfig:
    """输出文件列名配置"""
    
    # 特征名称映射（英文 -> 中文）
    FEATURE_NAMES = {
        "sex": "性别",
        "fda_year": "FDA上报年份",
        "age_grp": "年龄段",
        "occr_country": "发生国家",
        "reporter_country": "上报国家",
        "rept_cod": "报告类型",
        "reac_pt": "不良反应信息",
        "cout_cod": "不良反应结果",
        "route": "给药途径",
        "rpsr_cod": "报告来源类型",
        "indi_pt": "适应症",
    }
    
    # 主信号挖掘结果列名
    SIGNAL_COLUMNS = [
        "PT中文", "SOC", "SOC中文", "a", "b", "c", "d",
        "ROR值", "ROR95%下限", "ROR95%上限", "log2ROR", "ROR信号是否生成",
        "PRR值", "卡方值", "PRR信号是否生成",
        "IC-2SD", "BCPNN信号是否生成",
        "Q值", "Q95%下限", "Q95%上限", "Yule's Q信号是否生成",
        "泊松概率", "泊松概率信号是否生成",
        "卡方值", "卡方信号是否生成",
        "六种信号是否均生成",
    ]
    
    # 性别差异化信号结果列名
    SEX_SIGNAL_COLUMNS = [
        "PT中文", "SOC", "SOC中文",
        "女性患者PT计数(a)", "b", "c", "d",
        "ROR值", "log2ROR", "ROR信号是否生成",
        "风险更高的性别",
    ]
    
    # 年龄差异化信号结果列名
    AGE_SIGNAL_COLUMNS = [
        "PT中文", "SOC", "SOC中文",
        "目标年龄PT计数(a)", "b", "c", "d",
        "ROR值", "log2ROR", "ROR信号是否生成",
        "风险更高的年龄群体",
    ]
    
    # 地区差异化信号结果列名
    REGION_SIGNAL_COLUMNS = [
        "PT中文", "SOC", "SOC中文",
        "目标地区PT计数(a)", "b", "c", "d",
        "ROR值", "log2ROR", "ROR信号是否生成",
        "风险更高的地区",
    ]
    
    # 统计计数结果列名
    STAT_TOTAL_COLUMN = "计数"
    STAT_PERCENT_COLUMN = "占比"
    STAT_PT_INDEX_NAME = "不良反应信息"
    STAT_PT_TOTAL_ROW = "不良反应总计"
    
    # 联合用药统计列名
    COMBINATION_DRUG_COLUMNS = ["药物名称", "数量"]


# ============================================================================
# 文件命名配置 / File Naming Configuration
# ============================================================================

class FileNameConfig:
    """文件命名模板配置"""
    
    # 统计结果文件后缀
    STAT_MSG_SUFFIX = "_stat_msg_{timestamp}.xlsx"
    ALL_MSG_SUFFIX = "_all_msg_{timestamp}.xlsx"
    PT_STAT_SUFFIX = "stat_pt_msg.xlsx"
    
    # 死亡信息文件后缀
    DEATH_MSG_SUFFIX = "_all_Death_msg.xlsx"
    
    # 信号挖掘结果文件后缀
    SIGNAL_SUFFIX = "signal.xlsx"
    COMBINATION_SUFFIX = "联合用药统计.xlsx"
    
    # 临时CSV文件名
    TEMP_CSV_FILES = {
        "signal": "SignalJudgeResults.csv",
        "sex": "SignalJudgeResults_sex.csv",
        "age": "SignalJudgeResults_age.csv",
        "region": "SignalJudgeResults_reg.csv",
    }
    
    # Sheet名称
    SHEET_NAMES = {
        "sex_stat": "sex_stat_msg",
        "age_stat": "age_stat_msg",
        "cty_stat": "cty_stat_msg",
        "pt_stat": "_PtStat_msg",
        "signal": "药品-不良反应信号挖掘",
        "sex_signal": "性别差异化",
        "age_signal": "年龄差异化",
        "region_signal": "地区差异化",
        # 更多sheet名称的英文版本
        "signal_en": "Drug-AE Signal Detection",
        "sex_signal_en": "Sex Differential",
        "age_signal_en": "Age Differential", 
        "region_signal_en": "Region Differential",
    }
    
    # 文件编码
    CSV_ENCODING = "ANSI"
    EXCEL_ENGINE = "openpyxl"


# ============================================================================
# MedDRA查询配置 / MedDRA Query Configuration
# ============================================================================

class MedDRAConfig:
    """MedDRA数据库查询SQL模板"""
    
    # 查询PT中文名
    SQL_PT_CN = """
        SELECT pt_name FROM pt 
        WHERE pt_code LIKE (
            SELECT pt_code FROM ptE WHERE pt_name LIKE '{pt_name}'
        )
    """
    
    # 查询SOC英文名
    SQL_SOC_EN = """
        SELECT soc_name FROM socE 
        WHERE soc_code LIKE (
            SELECT soc_code FROM ptE WHERE pt_name LIKE '{pt_name}'
        )
    """
    
    # 查询SOC中文名
    SQL_SOC_CN = """
        SELECT soc_name FROM soc 
        WHERE soc_code LIKE (
            SELECT soc_code FROM socE WHERE soc_name LIKE '{soc_name}'
        )
    """
    
    # 通过LLT查询PT
    SQL_PT_FROM_LLT = """
        SELECT pt_name FROM ptE 
        WHERE pt_code LIKE (
            SELECT pt_code FROM lltE WHERE llt_name LIKE '{llt_name}'
        )
    """
    
    # 查询失败时的默认值
    NOT_FOUND_VALUE = "查询不到"


# ============================================================================
# SQL查询模板配置 / SQL Query Template Configuration
# ============================================================================

class SQLTemplateConfig:
    """MySQL查询SQL模板"""
    
    # 获取总不良反应数
    SQL_TOTAL_REACTION = """
        SELECT COUNT(pt) FROM reac 
        WHERE primaryid IN (
            SELECT drug.primaryid FROM drug, demo, indi 
            WHERE role_cod LIKE '{role_cod}'
            AND drug.primaryid = demo.primaryid 
            AND drug.primaryid = indi.primaryid
            {date_condition}
            {sex_condition}
            {indi_condition}
            {age_condition}
        )
    """
    
    # 获取特定PT在所有报告中的计数
    SQL_PT_COUNT_ALL = """
        SELECT COUNT(pt) FROM reac 
        WHERE primaryid IN (
            SELECT drug_ps1.primaryid FROM drug_ps1, demo 
            WHERE drug_ps1.primaryid = demo.primaryid 
            {date_condition}
            {sex_condition}
        ) 
        AND pt LIKE '{pt_name}'
    """


# ============================================================================
# 日志配置 / Logging Configuration
# ============================================================================

class LogConfig:
    """日志配置"""
    
    # 日志级别
    LOG_LEVEL = "INFO"
    
    # 日志格式
    LOG_FORMAT = "%(asctime)s - %(name)s - %(levelname)s - %(message)s"
    
    # 日志文件
    LOG_FILE = PROJECT_ROOT / "logs" / "signal_detection.log"
    
    # 是否输出到控制台
    CONSOLE_OUTPUT = True
    
    # 进度提示
    PROGRESS_MESSAGES = {
        "start_stat": "开始统计分析...",
        "finish_stat": "统计分析完成！",
        "start_signal": "信号挖掘开始......",
        "finish_signal": "信号挖掘完成！",
        "start_sex": "性别差异化信号挖掘开始......",
        "finish_sex": "性别差异化信号挖掘完成！",
        "start_age": "年龄差异化信号挖掘开始......",
        "finish_age": "年龄差异化信号挖掘完成！",
        "start_region": "地区差异化信号挖掘开始......",
        "finish_region": "地区差异化信号挖掘完成！",
        "start_combination": "联合用药统计开始...",
        "finish_combination": "联合用药统计完成！",
    }


# ============================================================================
# 显示/UI配置 / Display/UI Configuration
# ============================================================================

class DisplayConfig:
    """显示相关配置"""
    
    # 信号判断结果
    SIGNAL_YES = "是"
    SIGNAL_NO = "否"
    
    # 性别风险判断
    HIGHER_RISK_FEMALE = "女"
    HIGHER_RISK_MALE = "男"
    
    # 地区风险判断
    HIGHER_RISK_TARGET_REGION = "目标地区"
    HIGHER_RISK_OTHER_REGION = "其他地区"
    
    # 年龄风险判断模板
    HIGHER_RISK_AGE_GROUP = "年龄组{age_grp}"
    HIGHER_RISK_OTHER_AGE = "其他"
    
    # 数值精度
    PERCENT_DECIMAL_PLACES = 2
    PERCENT_FORMAT = "{:.2f}%"
    
    # 逗号替换（避免CSV问题）
    COMMA_REPLACEMENT = "，"


# ============================================================================
# 验证与默认值 / Validation & Defaults
# ============================================================================

class ValidationConfig:
    """数据验证配置"""
    
    # 空值标识
    NULL_VALUES = ["", None, "null", "NULL", "NaN", float("nan")]
    
    # 空年龄条件
    EMPTY_AGE_CONDITION = [[""], [""]]
    
    # 空适应症条件
    EMPTY_INDI_CONDITION = [""]
    
    # 空日期条件
    EMPTY_DATE_CONDITION = ["", ""]


# ============================================================================
# 便捷访问函数 / Convenience Functions
# ============================================================================

def get_mysql_config():
    """获取MySQL配置字典"""
    return MySQLConfig.get_pymysql_params()


def get_sqlalchemy_url():
    """获取SQLAlchemy连接URL"""
    return MySQLConfig.get_connection_string()


def get_meddra_db_path():
    """获取MedDRA数据库路径"""
    return str(SQLiteConfig.get_db_path())


def get_default_date_range():
    """获取默认日期范围"""
    return DateConfig.get_default_date_range()


def get_output_path(filename):
    """获取输出文件完整路径"""
    return OUTPUT_DIR / filename


def get_temp_path(filename):
    """获取临时文件完整路径"""
    return TEMP_DIR / filename

# ============================================================================
# 输出目录管理 / Output Directory Management
# ============================================================================

def create_run_output_dir(drug_names: list, timestamp: str = None) -> Path:
    """
    为每次运行创建独立的输出目录
    
    Parameters
    ----------
    drug_names : list
        药物名称列表
    timestamp : str, optional
        时间戳，如果不提供则自动生成
        
    Returns
    -------
    Path
        创建的输出目录路径
    """
    import datetime
    
    if timestamp is None:
        timestamp = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
    
    # 清理药物名称（移除特殊字符）
    clean_names = []
    for name in drug_names:
        clean_name = "".join(c for c in name if c.isalnum() or c in ('-', '_'))
        if clean_name:
            clean_names.append(clean_name)
    
    # 构建目录名：药物名称_时间戳
    drug_str = "&".join(clean_names[:3])  # 最多取前3个药物名
    if len(clean_names) > 3:
        drug_str += f"_等{len(clean_names)}种"
    
    dir_name = f"{drug_str}_{timestamp}"
    
    # 创建目录
    run_dir = OUTPUT_DIR / dir_name
    run_dir.mkdir(parents=True, exist_ok=True)
    
    print(f"输出目录已创建: {run_dir}")
    return run_dir


class RunContext:
    """
    运行上下文，管理当前运行的输出目录
    """
    _current_dir: Path = None
    _drug_names: list = None
    _timestamp: str = None
    
    @classmethod
    def init(cls, drug_names: list):
        """初始化运行上下文"""
        import datetime
        cls._drug_names = drug_names
        cls._timestamp = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
        cls._current_dir = create_run_output_dir(drug_names, cls._timestamp)
        return cls._current_dir
    
    @classmethod
    def get_output_dir(cls) -> Path:
        """获取当前运行的输出目录"""
        if cls._current_dir is None:
            # 如果未初始化，使用默认输出目录
            return OUTPUT_DIR
        return cls._current_dir
    
    @classmethod
    def get_output_path(cls, filename: str) -> Path:
        """获取输出文件的完整路径"""
        return cls.get_output_dir() / filename
    
    @classmethod
    def get_timestamp(cls) -> str:
        """获取当前运行的时间戳"""
        return cls._timestamp or ""
    
    @classmethod
    def reset(cls):
        """重置运行上下文"""
        cls._current_dir = None
        cls._drug_names = None
        cls._timestamp = None


# ============================================================================
# 配置验证 / Configuration Validation
# ============================================================================

def validate_config():
    """验证配置有效性"""
    errors = []
    
    # 检查MedDRA数据库文件是否存在
    meddra_path = SQLiteConfig.get_db_path()
    if not meddra_path.exists():
        errors.append(f"MedDRA数据库文件不存在: {meddra_path}")
    
    # 检查输出目录是否可写
    try:
        test_file = OUTPUT_DIR / ".write_test"
        test_file.touch()
        test_file.unlink()
    except Exception as e:
        errors.append(f"输出目录不可写: {OUTPUT_DIR}, 错误: {e}")
    
    if errors:
        print("配置验证失败:")
        for error in errors:
            print(f"  - {error}")
        return False
    
    print("配置验证通过")
    return True


# ============================================================================
# 模块初始化
# ============================================================================

if __name__ == "__main__":
    # 运行配置验证
    validate_config()
    
    # 打印关键配置信息
    print("\n当前配置信息:")
    print(f"  项目根目录: {PROJECT_ROOT}")
    print(f"  MySQL数据库: {MySQLConfig.DATABASE}@{MySQLConfig.HOST}")
    print(f"  MedDRA数据库: {SQLiteConfig.MEDDRA_DB_FILE}")
    print(f"  输出目录: {OUTPUT_DIR}")