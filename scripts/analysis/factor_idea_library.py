"""Build the read-only, offline experiment worksheet from concrete field metadata."""
from __future__ import annotations

import csv
import hashlib
import json
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "wq_research_v2" / "src"))
from wq_research_v2.expr_validator import (
    BinOpNode, CallNode, ExprValidator, IdentNode, LiteralNode, UnaryOpNode, _Parser, tokenize,
)

OUTPUT = ROOT / "docs" / "整理与研究" / "因子研究经验"
METADATA = ROOT / "data" / "job_os" / "metadata"
from factor_ledger_audit import analyze_expression
with (OUTPUT / "全局覆盖" / "表达式骨架.csv").open(encoding="utf-8-sig", newline="") as source:
    history_shapes = {r["skeleton"]: int(r["main_observed"]) for r in csv.DictReader(source)}
with (OUTPUT / "全局覆盖" / "全历史表达式骨架.csv").open(encoding="utf-8-sig", newline="") as source:
    full_history_shapes = {r["skeleton"]: int(r["guangzhou_observed"]) for r in csv.DictReader(source)}

# For each idea: coordinate, title, causal hypothesis, innovation arm, matched
# layer exchange or alternative mechanism, simpler ablation, rejection criterion.
# All identifiers must exist in the corresponding D1 field snapshot except documented group keys.
DATA = """ASI|新闻方向与日内意见一致性|同样新闻平均情绪下，意见分裂可能预示较低确定性|rank(divide(vec_avg(mws76_score),max(vec_stddev(mws76_score),0.1)))|divide(rank(vec_avg(mws76_score)),max(rank(vec_stddev(mws76_score)),0.1))|rank(vec_avg(mws76_score))|真实多值日期占比过低或对照收益及独立性未改善
ASI|主导尾部催化|最强利好或最强利空可能比平均影响更重要|rank(subtract(vec_max(mws76_score),abs(vec_min(mws76_score))))|subtract(rank(vec_max(mws76_score)),rank(abs(vec_min(mws76_score))))|rank(vec_max(mws76_score))|极值由单日个别新闻控制或跨年方向不稳定
ASI|情绪幅度与新闻密度|新闻多寡刻画冲击强度，方向与数量应可拆解|ts_zscore(vec_sum(mws76_score),22)|rank(ts_delta(vec_count(mws76_score),5))|ts_zscore(vec_avg(mws76_score),22)|数量只追踪规模、没有额外解释力或向量实际单值
ASI|新闻极差中的信号可靠性|min/max 差异反映观点冲突，方向与冲突联合|divide(vec_avg(mws76_score),max(vec_range(mws76_score),0.1))|group_rank(vec_range(mws76_score),industry)|vec_avg(mws76_score)|极差几乎恒零或分裂度只解释换手
ASI|情绪与供应商可信度共同出现|情绪仅在实体识别置信度较高的信息中发挥作用|if_else(greater_equal(rank(vec_avg(mws76_confidence)),0.6),rank(vec_avg(mws76_score)),0.5)|min(rank(vec_avg(mws76_score)),rank(vec_avg(mws76_confidence)))|rank(vec_avg(mws76_score))|置信度字段并非同一实体粒度或方向增益消失
EUR|新闻新颖度按相对地位变化|重复报道与真正新消息的价格影响可能不同|ts_delta(group_rank(vec_avg(mws46_ens),industry),5)|group_rank(ts_delta(vec_avg(mws46_ens),5),industry)|group_rank(vec_avg(mws46_ens),industry)|陈旧时间戳或重复事件无法分辨时不可晋级
GBR|新闻置信度的低噪声时段|仅在置信度较高且中性概率较低的时段，事件冲击可能更大|if_else(and(greater(rank(vec_avg(nws104_confidence)),0.6),less_equal(rank(vec_avg(nws104_prob_ntr)),0.4)),rank(vec_avg(nws104_confidence)),0.5)|rank(ts_sum(if_else(less(rank(vec_avg(nws104_prob_ntr)),0.4),vec_avg(nws104_confidence),0),5))|rank(vec_avg(nws104_confidence))|来源只度量信心而无收益方向或门控过稀导致集中
ASI|基本面信息新鲜度折扣|收益质量只有近期修正时才反映新增信息|divide(group_zscore(ts_backfill(fnd44_jones_cf_accruals,66),industry),max(days_from_last_change(fnd44_jones_cf_accruals),1))|group_zscore(divide(ts_backfill(fnd44_jones_cf_accruals,66),max(days_from_last_change(fnd44_jones_cf_accruals),1)),industry)|group_zscore(ts_backfill(fnd44_jones_cf_accruals,66),industry)|更新日期不可靠或折扣造成低覆盖与集中
ASI|上一有效财报修正幅度|离散披露变化与普通日差异应分开|group_rank(subtract(ts_backfill(fnd44_modified_jones_cf_accruals,66),last_diff_value(fnd44_modified_jones_cf_accruals,66)),industry)|ts_delta(group_rank(ts_backfill(fnd44_modified_jones_cf_accruals,66),industry),22)|group_rank(ts_delta(ts_backfill(fnd44_modified_jones_cf_accruals,66),22),industry)|实测为数据库补录而非发布变化，或换手代价超过收益
ASI|第二有效观测的异常跳跃|相比最近值更早的有效报价可识别真实事件跳变|rank(subtract(kth_element(fnd17_atotd,66,k=1),kth_element(fnd17_atotd,66,k=2)))|group_rank(subtract(ts_backfill(fnd17_atotd,66,k=1),ts_backfill(fnd17_atotd,66,k=2)),industry)|rank(ts_delta(ts_backfill(fnd17_atotd,66),22))|有效观测非真正新信息或数值单位未一致；ts_backfill 两臂在当前观测有效时通常均保留当前原值，差为0，仅作为缺失期机制而非 kth_element 的等价替代
EUR|缺失覆盖自身的信息|机构覆盖减少与增加可能先于收益数据变化|reverse(rank(ts_delta(ts_count_nans(directional_indicator_2,66),22)))|group_zscore(ts_sum(is_nan(directional_indicator_2),22),industry)|rank(ts_backfill(directional_indicator_2,22))|缺失由地域覆盖或供应商流量造成、发布时间不可辨
EUR|组内数据可用性与同行回填|在行业内同日或过去信息中借用同类样本，可改善局部覆盖但也会淡化个股信号|group_rank(group_backfill(directional_indicator_2,industry,21),industry)|group_backfill(group_rank(directional_indicator_2,industry),industry,21)|group_rank(ts_backfill(directional_indicator_2,21),industry)|行业共同覆盖不足、生成跨区偏差或损失个股排序
ASI|同行观测数量而非填补|数据覆盖在行业内突然恢复可能提供研究关注度信号|ts_delta(group_count(imb5_score,industry),22)|group_rank(ts_count_nans(imb5_score,66),industry)|rank(ts_count_nans(imb5_score,66))|行业数目变动仅反映股票纳入退出或 universe 规模
ASI|相对行业地位的上升速度|组内排名的趋势比绝对原值趋势具有不同经济含义|ts_regression(group_rank(ts_backfill(imb5_score,21),industry),ts_step(1),22,rettype=2)|group_rank(ts_regression(ts_backfill(imb5_score,21),ts_step(1),22,rettype=2),industry)|group_rank(ts_backfill(imb5_score,21),industry)|跨日本和非日本的趋势不稳或 PC 与已有 imb5 过高
ASI|相对行业超额稳定度|持续行业内强势与偶发极端信号区分|ts_ir(group_neutralize(imb5_score,industry),66)|group_neutralize(ts_ir(imb5_score,66),industry)|group_neutralize(imb5_score,industry)|平滑超额信号在稳健池消失或组方差接近零；ts_ir 的历史标准差也必须不接近零
ASI|行业相对地位的加速度|连续排名改善与一次性跃迁的交易压力不同|ts_delta(ts_delta(group_rank(imb5_score,industry),5),22)|group_rank(ts_delta(ts_delta(imb5_score,5),22),industry)|ts_delta(group_rank(imb5_score,industry),22)|二阶差分只增加噪声或收益不覆盖交易成本
ASI|历史峰谷先后顺序|高点比低点更近可能是趋势延续而非纯幅度大小|group_rank(subtract(ts_arg_min(imb5_score,66),ts_arg_max(imb5_score,66)),industry)|subtract(ts_arg_min(group_rank(imb5_score,industry),66),ts_arg_max(group_rank(imb5_score,industry),66))|group_rank(ts_delta(imb5_score,66),industry)|集中在单日反转、近两年方向相反
ASI|局部最大值回撤与区间位置|近期走势偏离历史极值可能反映回归或失速|group_rank(divide(ts_max_diff(imb5_score,66),max(ts_std_dev(imb5_score,66),0.01)),industry)|ts_max_diff(group_scale(imb5_score,industry),66)|ts_scale(imb5_score,66)|低波动字段除法夸大离群点或 T 上升而收益无增量
USA|快慢信号期限背离|隐含波动方向的短长周期差异反映风险定价变化|group_zscore(subtract(ts_mean(opt3_volcallitm,5),ts_mean(opt3_volcallitm,66)),industry)|subtract(ts_mean(group_zscore(opt3_volcallitm,industry),5),ts_mean(group_zscore(opt3_volcallitm,industry),66))|group_zscore(ts_delta(opt3_volcallitm,22),industry)|慢端过度平滑使 S 衰减或者期限不具有经济可比性
USA|看跌与看涨波动偏度|同 moneyness 看跌看涨波动差可能反映对冲压力|ts_quantile(subtract(opt3_volputitm,opt3_volcallitm),66)|subtract(ts_quantile(opt3_volputitm,66),ts_quantile(opt3_volcallitm,66))|rank(subtract(opt3_volputitm,opt3_volcallitm))|不可比执行价或缺失覆盖导致伪偏度
USA|不同价内程度的期权尺度归一|相对波动端的变化可能较绝对波动更稳定，检验横截面对齐|group_rank(divide(opt3_volcallitm,max(opt3_volputatm,0.01)),industry)|divide(group_scale(opt3_volcallitm,industry),max(group_scale(opt3_volputatm,industry),0.01))|rank(opt3_volcallitm)|期限或 moneyness 不同导致混淆，分母异常频率高
USA|价差和新闻冲击的条件状态|新闻影响可能取决于报价流动性，但价差异常时成交成本高|if_else(greater(rank(divide(subtract(fifth_ask_price_int60,fifth_bid_price_int60),max(abs(fifth_bid_price_int60),0.01))),0.7),0.5,rank(headline_sentiment_average))|ts_mean(if_else(less_equal(rank(divide(subtract(fifth_ask_price_int60,fifth_bid_price_int60),max(abs(fifth_bid_price_int60),0.01))),0.7),headline_sentiment_average,0),5)|rank(headline_sentiment_average)|过度缩小持仓、报价时间或单位不一致，成本后无提升
ASI|信号风险平价式赋权|同等韧性分数在高波动股票中风险预算更高|group_rank(divide(imb5_score,max(rsk68_weight_volatility_short,0.01)),industry)|divide(group_scale(imb5_score,industry),max(group_scale(rsk68_weight_volatility_short,industry),0.01))|group_rank(imb5_score,industry)|仅向低波动暴露倾斜或 robust/JPN 检查下降
ASI|相关性强弱与风险因子共动|信号与风险 beta 的同步程度可作为状态判别|ts_corr(imb5_score,rsk68_beta,66)|ts_corr(group_rank(imb5_score,industry),group_rank(rsk68_beta,industry),66)|group_rank(imb5_score,industry)|相关系数不稳定、常数输入或独立收益无增量
ASI|动态共同变化的大小|相关性忽略尺度，协方差可对波动方向联合定价但需分开验证|group_zscore(ts_covariance(imb5_score,rsk68_weight_volatility_short,66),industry)|ts_covariance(group_rank(imb5_score,industry),group_rank(rsk68_weight_volatility_short,industry),66)|group_rank(imb5_score,industry)|结果主要由波动量纲控制而非共同变化
USA|风险残差截面正交|去除期权波动主成分后保留特定方向|vector_neut(rank(subtract(opt3_volputitm,opt3_volcallitm)),rank(rsk65_mfm_etfm4_srisk))|rank(vector_neut(subtract(opt3_volputitm,opt3_volcallitm),rsk65_mfm_etfm4_srisk))|rank(subtract(opt3_volputitm,opt3_volcallitm))|残差失去收益、PC无下降或风险解释力不足
ASI|条件回归的非线性剩余信息|韧性分数剥离与 beta 的历史相关后，剩余部分可能更独立|group_rank(ts_regression(imb5_score,rsk68_beta,66,rettype=0),industry)|ts_regression(group_rank(imb5_score,industry),group_rank(rsk68_beta,industry),66,rettype=0)|group_rank(imb5_score,industry)|残差对小样本极敏感、PC不降或无法完成
GBR|借券成本与账户贷款期限|长期间的借券供需变化可能反映空头维持成本|group_rank(divide(vec_avg(rsk60_offer),max(vec_avg(average_loan_duration_days_p5_d1),1)),industry)|divide(group_rank(vec_avg(rsk60_offer),industry),max(group_rank(vec_avg(average_loan_duration_days_p5_d1),industry),0.1))|group_rank(vec_avg(rsk60_offer),industry)|借券利率与期限单位不可比、成本后收益不足或集中
GBR|空借费期限内异常压力|当前借券费相对于此前的变动可能体现供给紧缩|ts_rank(ts_delta(vec_avg(rsk60_offer),5),66)|ts_delta(ts_rank(vec_avg(rsk60_offer),66),5)|rank(vec_avg(rsk60_offer))|报价本身并不发生变化或仅是数据时间聚合噪声
EUR|机构持有比例变化|机构持仓占全部持仓比率的变化可能反映资产再配置|group_rank(ts_delta(divide(aggregate_equity_value_institutions,max(aggregate_equity_value_all_owners,1)),22),industry)|ts_delta(group_rank(divide(aggregate_equity_value_institutions,max(aggregate_equity_value_all_owners,1)),industry),22)|rank(divide(aggregate_equity_value_institutions,max(aggregate_equity_value_all_owners,1)))|披露周期错位、分母非同口径或收益仅由规模暴露解释
ASI|行业内资金集中份额|股票占行业已报告配置规模的比例可刻画持仓拥挤|rank(divide(security_holding_usd_value,max(group_sum(security_holding_usd_value,industry),1)))|group_rank(ts_delta(security_holding_usd_value,22),industry)|group_rank(security_holding_usd_value,industry)|组内样本过少、行业切换造成伪变化或资金规模暴露过高
ASI|行业持有中枢与个股偏离|采用正值资金字段，比较相对组调和中枢与通常组标准化|group_rank(divide(security_holding_usd_value,max(group_mean(max(security_holding_usd_value,1),1,industry),1)),industry)|ts_delta(divide(security_holding_usd_value,max(group_mean(max(security_holding_usd_value,1),1,industry),1)),22)|group_zscore(security_holding_usd_value,industry)|group_mean 的正域由 max(x,1) 保证；若零负值频繁，1 USD 地板改变语义则停止
ASI|行业同侪异质性变化|行业资金分散度改变时个股配置的意义也不同|group_rank(divide(security_holding_usd_value,max(group_std_dev(security_holding_usd_value,industry),1)),industry)|ts_delta(group_std_dev(security_holding_usd_value,industry),22)|group_rank(security_holding_usd_value,industry)|单个巨额持仓控制组方差或分组输出全同
ASI|动态大小盘组内排序|同样韧性分数在不同资金容量的股票中代表不同回报潜力|group_rank(imb5_score,densify(bucket(rank(imb5_mktcap),range="0,1,0.2")))|ts_delta(group_rank(imb5_score,densify(bucket(rank(imb5_mktcap),range="0,1,0.2"))),22)|group_rank(imb5_score,industry)|桶太少或成员过于稀疏，股票迁移造成高换手
ASI|地区行业二维相对位置|跨国市场的组内同行比较可减少国家结构偏差|ts_zscore(group_rank(imb5_score,group_cartesian_product(country,industry)),66)|group_rank(ts_zscore(imb5_score,66),group_cartesian_product(country,industry))|group_rank(imb5_score,industry)|交叉单元稀疏或日本/稳健池检验恶化
USA|资金流的尾部风险|短售量跨期跳变的尾部厚度可能区别于一般换手|group_rank(ts_kurtosis(ts_delta(short_sale_volume,1),66),industry)|ts_kurtosis(group_rank(ts_delta(short_sale_volume,1),industry),66)|group_rank(ts_std_dev(short_sale_volume,66),industry)|零值、异常报告或孤立事件主导尾部统计
USA|价格相对累积轨迹|复合价格相对变化与简单窗口收益对比，核对路径信息|group_rank(ts_product(divide(max(fifth_bid_price_int60,0.01),max(ts_delay(fifth_bid_price_int60,1),0.01)),10),industry)|group_rank(ts_sum(log(divide(max(fifth_bid_price_int60,0.01),max(ts_delay(fifth_bid_price_int60,1),0.01))),10),industry)|group_rank(ts_returns(max(fifth_bid_price_int60,0.01),10),industry)|先确认合法正价格，若地板改变多日数据即停止；三者在正常价格序列近似等价时仅作为代数对照
USA|中间情绪分布与输出尺度|情绪偏态与可比尺度影响持仓极端权重|normalize(winsorize(pasteurize(headline_sentiment_average),std=3),useStd=true,limit=3)|winsorize(normalize(pasteurize(headline_sentiment_average),useStd=true,limit=3),std=3)|rank(headline_sentiment_average)|仅单调变换后 rank 等价，异常值抑制未改善持仓指标
ASI|财报比值尺度压缩|资产负债金额跨标的尺度差异，先保证正值再压缩异常尾部|group_zscore(log(max(abs(fnd17_atotd),1)),industry)|signed_power(group_zscore(fnd17_atotd,industry),0.5)|group_zscore(fnd17_atotd,industry)|绝对值掩盖负债符号、币种口径不同或压缩损失信息
ASI|持仓规模平方根与反比例对照|机构持仓量级右偏，可检验小规模持仓信息与大规模拥挤|group_neutralize(sqrt(max(security_holding_usd_value,0)),industry)|group_neutralize(inverse(max(security_holding_usd_value,1)),industry)|group_neutralize(security_holding_usd_value,industry)|反向样本需预设小持仓假设，截面排序等价或分母主导则不推进
ASI|尾部厚度与方向强度|强信号方向可能需非线性赋权，不过排序前单调变换可能无效|signed_power(group_zscore(imb5_score,industry),1.5)|group_zscore(signed_power(imb5_score,1.5),industry)|group_zscore(imb5_score,industry)|组内幅值差变小或仅相同排序；低尾覆盖、过度集中则退回
ASI|多空持仓的非对称成本假设|若空头成本更高，输出空间须显式测方向强度|scale(quantile(imb5_score,driver="gaussian"),longscale=1.5,shortscale=0.5)|quantile(scale(imb5_score,longscale=1.5,shortscale=0.5),driver="gaussian")|quantile(imb5_score,driver="gaussian")|置内后排序不变为预期反例；置外若成本后收益或 robust下降则退回
USA|情绪信号低幅变化去抖|小幅情绪冲击可能为噪声，大幅变化应保持时效|hump(group_zscore(headline_sentiment_average,industry),hump=0.01)|group_zscore(hump(headline_sentiment_average,hump=0.01),industry)|group_zscore(headline_sentiment_average,industry)|静态权重或 S 大幅下降且 T 改善不能抵偿
USA|换手目标在两层的位置|目标换手算子放在组前与组后可能出现不同组内再排序行为|ts_target_tvr_hump(group_rank(headline_sentiment_average,industry),lambda_min=0,lambda_max=1,target_tvr=0.1)|group_rank(ts_target_tvr_decay(headline_sentiment_average,lambda_min=0,lambda_max=1,target_tvr=0.1),industry)|group_rank(headline_sentiment_average,industry)|先单独核验 hump 与 decay 对照；换手低于目标同时 F、S 降则停止
USA|中值区间抑制交易|截面信号中间地带弱时减少低确信度持仓|tail(group_rank(headline_sentiment_average,industry),lower=0.35,upper=0.65,newval=0.5)|group_rank(tail(headline_sentiment_average,lower=-0.1,upper=0.1,newval=0),industry)|group_rank(headline_sentiment_average,industry)|被置中的股票比例过大、持仓集中或实际情绪标度不明确
EUR|社会关注度与情绪分歧门控|关注度激增但情绪温和可能表示未定价的关注冲击|if_else(or(greater(rank(scl12_buzz),0.8),less(rank(scl12_buzz),0.2)),group_zscore(scl12_sentiment,industry),0)|group_zscore(if_else(greater(rank(scl12_buzz),0.8),scl12_sentiment,0),industry)|group_zscore(scl12_sentiment,industry)|上下尾机制相反应拆开检验，不能把高度稀疏组合当普遍信号
USA|事件方向持续性与反转|离散情绪方向的累积与幅值累积体现不同反应|group_rank(ts_sum(sign(headline_sentiment_average),10),industry)|ts_sum(sign(group_zscore(headline_sentiment_average,industry)),10)|group_rank(ts_sum(headline_sentiment_average,10),industry)|符号信息量不足、均值和符号结果同簇或收益不稳
USA|新闻量级的非线性激增|保留数量的二次项可突出异常活跃个股|group_zscore(power(max(headline_news_count_normalized,0),2),industry)|power(max(group_scale(headline_news_count_normalized,industry),0),2)|group_zscore(headline_news_count_normalized,industry)|过度集中于极少数新闻事件或前后无有效幅值差异
USA|新闻情绪的方向切换门控|仅对方向修正真实出现时响应，历史/当前方向比较作为独立事件，而非普通趋势|if_else(and(not(is_nan(headline_sentiment_average)),not_equal(sign(headline_sentiment_average),sign(ts_delay(headline_sentiment_average,1)))),group_zscore(headline_sentiment_average,industry),0)|if_else(equal(sign(headline_sentiment_average),sign(ts_delay(headline_sentiment_average,1))),group_zscore(headline_sentiment_average,industry),0)|group_zscore(headline_sentiment_average,industry)|恒等方向切换或缺失处理导致事件样本不可靠
IND|资产流动性质量与困境风险|较低资产流动性在负面盈利历史下可能带来风险，再拆分质量主因|reverse(max(rank(nonliquid_asset_ratio),rank(fnd90_qes_gamef_negative_earnings)))|reverse(min(rank(nonliquid_asset_ratio),rank(fnd90_qes_gamef_negative_earnings)))|reverse(rank(nonliquid_asset_ratio))|资金成本、强度和方向受行业/币种影响，或两腿高度同源
IND|涨跌停约束的方向差异|上下可交易空间不对称可能产生交易摩擦信号|group_rank(subtract(max_price_increase_ratio,max_price_decrease_ratio),industry)|subtract(group_rank(max_price_increase_ratio,industry),group_rank(max_price_decrease_ratio,industry))|rank(max_price_increase_ratio)|离散涨跌停规则近乎市场常量或无可交易覆盖
IND|财报前后时间状态|最近报告的有效期决定盈利信息更新速度|ts_delta(group_rank(ern3_pre_interval,industry),5)|group_rank(ts_delta(ern3_pre_interval,5),industry)|group_rank(ern3_pre_interval,industry)|仅体现日期、报告日历或未来预告，不能作为收益证据
GBR|内幕人净交易方向|买卖量的相对差异反映管理层对价格的私人信息|group_rank(divide(subtract(avg_secondary_buy_shares,avg_secondary_sell_shares),max(abs(avg_secondary_sell_shares),1)),industry)|subtract(group_rank(avg_secondary_buy_shares,industry),group_rank(avg_secondary_sell_shares,industry))|group_rank(avg_secondary_buy_shares,industry)|卖方为0导致比例主导或交易披露非同步
GBR|共同网络与竞争关系|竞争关联强的标的中相对表现可能反映传播结构|ts_delta(group_rank(oth455_competitor_n2v_p10_q200_w1_pca_fact1_value,industry),22)|group_rank(ts_delta(oth455_competitor_n2v_p10_q200_w1_pca_fact1_value,22),industry)|group_rank(oth455_competitor_n2v_p10_q200_w1_pca_fact1_value,industry)|PCA 符号无固定经济方向，跨期或样本不稳定即退库
GLB-TOPDIV3000|预测惊奇与盈利质量交互|预测上修若由高盈利质量支持，可能具有长期超额；仅在GLB准入后测试|min(group_rank(anl10_cpsfy2_pred_surps_v1_6286,country),group_rank(fnd44_fscore,country))|group_rank(min(rank(anl10_cpsfy2_pred_surps_v1_6286),rank(fnd44_fscore)),country)|group_rank(anl10_cpsfy2_pred_surps_v1_6286,country)|其中一腿无独立信息、地区检验或相关性失败
GLB-TOPDIV3000|分析师前瞻预测与地区相对位置|相对同国家的预测惊奇提高，比绝对提高更接近当地估计变化|ts_decay_linear(group_zscore(anl10_cpsfy2_pred_surps_v1_6286,country),10)|group_zscore(ts_decay_linear(anl10_cpsfy2_pred_surps_v1_6286,10),country)|group_zscore(anl10_cpsfy2_pred_surps_v1_6286,country)|地区中性化窗口改变使 EMEA/APAC/AMER 不稳
GLB-TOPDIV3000|新闻负面词与正面词的新鲜冲击|使用同一新闻分类体系的正负词数比较事件方向，并与新颖度门控对照|group_rank(subtract(vec_sum(mws36_sentiment_words_positive),vec_sum(mws36_sentiment_words_negative)),country)|if_else(greater(group_rank(vec_avg(mws36_novelty),country),0.6),group_rank(subtract(vec_sum(mws36_sentiment_words_positive),vec_sum(mws36_sentiment_words_negative)),country),0.5)|group_rank(vec_avg(mws36_sentiment_words_positive),country)|词数受文本长度与语言偏差驱动或向量对齐失败
GBR|贷款利率偏离历史均值|价格偏离历史均值而非只看两端差分，可能反映借券供给意外|zscore(ts_av_diff(vec_avg(rsk60_offer),22))|ts_av_diff(zscore(vec_avg(rsk60_offer)),22)|rank(vec_avg(rsk60_offer))|借券费更新不稳定、跨标的单位不一致或超额不足以覆盖融资成本"""

GROUPS = {"market", "sector", "industry", "subindustry", "country", "exchange", "currency"}
validator = ExprValidator()
snapshots = {}
rows = []
ideas = []
used_ops = Counter()
seen_structures = set()
seen_payloads = {}


def structural(node):
    """An AST shape intentionally discards literal parameters and concrete field names."""
    if isinstance(node, CallNode):
        return (node.name, tuple(structural(child) for child in node.args),
                tuple((key, structural(child)) for key, child in sorted(node.kwargs.items())))
    if isinstance(node, BinOpNode):
        return (node.op, structural(node.left), structural(node.right))
    if isinstance(node, UnaryOpNode):
        return (node.op, structural(node.operand))
    if isinstance(node, IdentNode):
        return ("GROUP" if node.name in GROUPS else "FIELD",)
    if isinstance(node, LiteralNode):
        return ("PARAM", type(node.value).__name__)
    raise ValueError(type(node))


for index, line in enumerate(DATA.splitlines(), 1):
    coord, name, hypothesis, idea_expr, alternative, ablation, rejection = line.split("|")
    if coord not in snapshots:
        path = METADATA / f"{coord}.json"
        snapshot = json.loads(path.read_text(encoding="utf-8"))
        snapshots[coord] = (snapshot, {field["id"]: field for field in snapshot["fields"]}, path)
    snapshot, field_lookup, path = snapshots[coord]
    setting = {
        "region": snapshot["region"], "universe": snapshot["universe"], "delay": 1,
        "instrumentType": "EQUITY", "language": "FASTEXPR", "neutralization": "SUBINDUSTRY",
        "decay": 0, "truncation": 0.06, "pasteurization": "ON", "unitHandling": "VERIFY",
        "nanHandling": "OFF", "maxTrade": "ON" if snapshot["region"] in {"ASI", "KOR", "HKG"} else "OFF",
        "testPeriod": "P0Y0M", "visualization": False,
    }
    ident = f"IDEA-{index:02d}"
    variants = []
    for arm, expression in (("candidate", idea_expr), ("layer_or_mechanism_comparison", alternative),
                            ("simpler_baseline", ablation)):
        result = validator.validate(expression, setting)
        if not result.valid:
            raise ValueError((ident, arm, result.errors, expression))
        fields = [field_lookup[key] for key in result.fields_used]
        categories = sorted({field["category"]["id"] for field in fields})
        if len(categories) > 2:
            raise ValueError((ident, arm, categories))
        structure = analyze_expression(expression)[-1]
        fingerprint = hashlib.sha256(structure.encode()).hexdigest()[:16]
        seen_structures.add(fingerprint)
        used_ops.update(set(result.operators_used))
        arm_id = f"{ident}:{arm}"
        duplicate_of = seen_payloads.get(result.payload_fingerprint, "")
        seen_payloads.setdefault(result.payload_fingerprint, arm_id)
        variants.append({
            "arm": arm, "expression": expression, "categories": categories,
            "fields": [{k: field[k] for k in ["id", "type", "dataset", "category", "description", "coverage", "dateCoverage"]}
                       for field in fields], "settings": setting, "operators": sorted(set(result.operators_used)),
            "operator_calls": result.total_counted_calls, "structure_hash": fingerprint,
            "normalized_structure": structure, "main_history_structure_count": history_shapes.get(structure, 0),
            "guangzhou_history_structure_count": full_history_shapes.get(structure, 0),
            "duplicate_of": duplicate_of, "payload_fingerprint": result.payload_fingerprint,
            "local_grammar_valid": True, "local_grammar_warnings": result.warnings,
        })
        rows.append({
            "idea_id": ident, "idea": name, "region": setting["region"], "universe": setting["universe"],
            "categories": " + ".join(categories), "field_types": "; ".join(f"{f['id']}={f['type']}" for f in fields),
            "datasets": "; ".join(sorted({f["dataset"]["id"] for f in fields})),
            "variant": arm, "expression": expression, "settings_json": json.dumps(setting, ensure_ascii=False),
            "payload_fingerprint": result.payload_fingerprint, "duplicate_of": duplicate_of,
            "operators": "; ".join(result.operators_used), "ast_structure": fingerprint,
            "normalized_structure": structure, "main_history_structure_count": history_shapes.get(structure, 0),
            "guangzhou_history_structure_count": full_history_shapes.get(structure, 0),
            "operator_calls": result.total_counted_calls,
            "snapshot": str(path.relative_to(ROOT)), "hypothesis": hypothesis, "reject_if": rejection,
            "stage": "1", "program": "RA exploration; classify RA/ATOM/PPA before later gates",
            "planned_status": "USE_SHARED_BASELINE" if duplicate_of else "NOT_RUN", "static_validation": "PASS",
        })
    ideas.append({
        "id": ident, "idea": name, "hypothesis": hypothesis, "coordinate": coord,
        "rejection": rejection, "snapshot": str(path.relative_to(ROOT)), "variants": variants,
    })

allowed = set(validator.allowed_ops)
missing = allowed - set(used_ops)
candidate_shapes = {idea["variants"][0]["normalized_structure"] for idea in ideas}
novel_to_main = candidate_shapes - history_shapes.keys()
novel_to_all = candidate_shapes - {key for key, count in full_history_shapes.items() if count}
print("ideas", len(ideas), "arms", len(rows), "shapes", len(seen_structures),
      "operators", len(used_ops), "missing", sorted(missing),
      "candidate_shapes", len(candidate_shapes), "absent_main", len(novel_to_main), "absent_all", len(novel_to_all))
assert not missing, missing

with (OUTPUT / "待验证实验表达式.csv").open("w", encoding="utf-8-sig", newline="") as handle:
    writer = csv.DictWriter(handle, fieldnames=list(rows[0]))
    writer.writeheader()
    writer.writerows(rows)

with (OUTPUT / "新骨架研究卡.json").open("w", encoding="utf-8") as handle:
    json.dump(ideas, handle, ensure_ascii=False, indent=2)
    handle.write("\n")

md = [
    "# 全新骨架与 Idea 库（2026-12-18）", "",
    "以下均为待验证的研究提案。依据广州主库及本审计可读取的广州历史库共 1,733 种已完成可解析表达式的标准化 AST 结构进行比较（同一字段复用关系保留，具体字段和参数值归一）。这只检验相同结构，不证明不存在数学等价表达式或其它账本上的试验。不能把每次移动位置、改参数、改字段或代数等价形态计为独立经济机制。实验中的换层或对照有时会改变数学含义，因此另设简单基准进行辨析。", "",
    f"- 研究问题 {len(ideas)} 组，表达式对照 {len(rows)} 条，按表达式和完整设置精确去重 {len(seen_payloads)} 个载荷；其余 {len(rows)-len(seen_payloads)} 条为共享对照，在 CSV 的 duplicate_of 中定位、不重复发单。参数无关 AST 结构 {len(seen_structures)} 种（基准与对照均计入，不代表独立信号数）。",
    f"- 主候选结构去重后 {len(candidate_shapes)} 种，其中 {len(novel_to_main)} 种在广州主库已完成表达式骨架表中无同结构记录；{len(candidate_shapes)-len(novel_to_main)} 种已有同结构记录。同一候选集合在广州全历史可读库中 {len(novel_to_all)} 种无同结构记录，{len(candidate_shapes)-len(novel_to_all)} 种已有记录；数学等价和未读到的历史记录不在该结论范围。",
    f"- 当前项目合法算子覆盖 {len(used_ops)}/{len(allowed)} 个。所有表达式均通过仓库 ExprValidator 本地静态校验，字段来自对应 D1 坐标旧快照，类别由快照核对（≤2）。Gold 权限、字段当前可用性与签名仍须按实时算子/字段目录再检查；这里没有进行线上回测。",
    "- 主动收录已知或理论上可能等价的反例，例如单调变换置于 quantile 内、日价格比的复利连乘与对数和、group 内纯单调变换。此类只用于语义对照，不参加独立 Idea 成功计数。",
    "- 目前数据快照可定位 USA/TOP3000、EUR/TOP1200、ASI/MINVOL1M、GBR/TOP700、IND/TOP500、GLB/TOPDIV3000。其它地区须从最新实时字段清单中选同机制字段，单独保留元数据与方向，不能据此认为能直接移植。",
    "- GLB 研究仅在已满足项目 opt-in 条件时执行，IDEA-55/56/57 的字段来自旧快照，其中相关字段 officialTheme3x=False；12-07 至 01-03 主题须重新确认当前倍率和字段匹配，不能沿用旧3x假设。涉及参数、类别、阶段、最终门槛按当前仓库规则。",
    "- IDEA-01 至 05 的 mws76_score 说明涵盖 sentiment(-1/0/1) 和 MMN tag，mws76_confidence 涉及两种刻度；须核实事件类别、同粒度、量纲与真多值性。不可把不同含义的向量混合后视为情绪分歧。IDEA-23 至 27 涉及 rsk68 的字段描述有 European asset/instrument 字样；快照 ASI 坐标可见并不能保证真实经济语义适用于亚洲，先核样本及供应商覆盖。", "",
    "[完整机器可读研究卡](新骨架研究卡.json) · [实验执行表（CSV）](待验证实验表达式.csv) · [待验证实验清单](待验证实验清单.md)", "",
    "## 研究问题和表达式对照", "",
]
for idea in ideas:
    variants = idea["variants"]
    main = variants[0]
    setting = main["settings"]
    md += [
        f"### {idea['id']} {idea['idea']}", "",
        f"**机制与假设**　{idea['hypothesis']}。",
        f"**坐标**　{setting['region']}/{setting['universe']}/D1，主候选类别 {' + '.join(main['categories'])}。",
        f"**广州主库同 AST 结构观察数**　候选 {main['main_history_structure_count']}，换层/对照 {variants[1]['main_history_structure_count']}，基准 {variants[2]['main_history_structure_count']}。0 表示该结构未在主库已完成表达式中匹配；广州全历史可读库对应为 {main['guangzhou_history_structure_count']} / {variants[1]['guangzhou_history_structure_count']} / {variants[2]['guangzhou_history_structure_count']}。",
        f"**对应字段**　" + "；".join(f"`{f['id']}`（{f['dataset']['id']}，{f['type']}，覆盖 {f['coverage']:.1%}）" for f in main["fields"]) + "。",
        "",
        f"- 候选结构　`{main['expression']}`",
        f"- 换层或机制对照　`{variants[1]['expression']}`",
        f"- 简单基准和消融　`{variants[2]['expression']}`",
        f"- 否决条件　{idea['rejection']}。",
        f"- 字段及设置依据　`{idea['snapshot']}`；完整字段类型、说明、日期覆盖、设置和静态 warning 在研究卡。",
        "",
    ]
md += [
    "## 合法算子的计划覆盖", "",
    "以下次数仅为本次提案三臂中至少出现一次的表达式数。历史实测次数见主审计；同义或代数等价表达式应优先合并。", "",
    "| 算子 | 表达式覆盖数 |", "| --- | ---: |",
]
md += [f"| {op} | {used_ops[op]} |" for op in sorted(used_ops)]
md += ["", "阶段 1 前先复核所有字段可用性、数据日期、单位及向量多值真实性。字段覆盖可以证明可见性，不能证明有效经济信号或真实多值。", ""]
(OUTPUT / "全新骨架与Idea库.md").write_text("\n".join(md), encoding="utf-8")
