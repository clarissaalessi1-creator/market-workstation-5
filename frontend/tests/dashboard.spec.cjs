const { test, expect } = require('@playwright/test');
test('dashboard displays backtest and supports parameter changes', async ({page}) => {
  const candles = [10,10,10,12,14,8,7].map((p,i)=>({candle_time:new Date(Date.UTC(2026,0,1,0,i)).toISOString(),open:p,high:p+1,low:p-1,close:p,volume:100,is_complete:1}));
  await page.route('**/api/candles', route=>route.fulfill({json:{candles}}));
  await page.route('**/api/backtest?*', route=>{
    const params = new URL(route.request().url()).searchParams;
    if (+params.get('short') >= +params.get('long')) return route.fulfill({status:422,json:{detail:'Require integer SMA windows'}});
    return route.fulfill({json:{assumptions:'Completed candles only',bars_used:7,indicators:candles.map((c,i)=>({time:c.candle_time,short_sma:i>=1?10:null,long_sma:i>=2?10:null,signal:i===3?'BUY':'HOLD'})),orders:[{signal_time:candles[3].candle_time,side:'BUY',status:'filled',fill_time:candles[4].candle_time}],trades:[{time:candles[4].candle_time,side:'BUY',quantity:6,price:14,fee:1,realized_pnl:0,cash_after:15}],equity_curve:[],account:{cash:15,shares:6,realized_pnl:0,unrealized_pnl:-1,total_equity:99,total_return_pct:-1,max_drawdown_pct:1}}});
  });
  await page.goto('http://127.0.0.1:5173');
  await expect(page.getByText('Simulated order history')).toBeVisible();
  await expect(page.getByText('6 AAPL')).toBeVisible();
  await expect(page.getByText('Crossovers: 1',{exact:false})).toBeVisible();
  await page.getByLabel('Short SMA').fill('40');
  await page.getByRole('button',{name:/Run backtest/}).click();
  await expect(page.getByText('Require integer SMA windows')).toBeVisible();
  await page.getByLabel('Short SMA').fill('2');
  await page.getByLabel('Long SMA').fill('3');
  const response = page.waitForResponse(r=>r.url().includes('short=2&long=3'));
  await page.getByRole('button',{name:/Run backtest/}).click();
  await response;
  await expect(page.getByText('Require integer SMA windows')).toHaveCount(0);
  await page.getByRole('button',{name:'Start recorded playback'}).click();
  await page.getByRole('button',{name:'Pause',exact:true}).click();
  await expect(page.getByRole('button',{name:'Step',exact:true})).toBeVisible();
  await page.getByRole('button',{name:'Exit playback'}).click();
  await expect(page.getByText('Simulated order history')).toBeVisible();
});
