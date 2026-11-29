import React from 'react';
export default class AppErrorBoundary extends React.Component<React.PropsWithChildren, {error: string|null}> {
  state = {error: null as string|null};
  static getDerivedStateFromError(error: Error) { return {error: String(error.message || error)}; }
  componentDidCatch(error: Error, info: React.ErrorInfo) { console.error('TKB render error', error, info.componentStack); }
  render() {
    if (this.state.error !== null) return <main style={{padding:24}}><section className="panel" role="alert"><h2>Giao diện gặp lỗi</h2><p>Hãy tải lại giao diện. Thao tác này không xóa CSDL. Các chỉnh sửa chưa lưu có thể bị mất.</p><details><summary>Chi tiết kỹ thuật</summary><pre style={{whiteSpace:'pre-wrap',overflowWrap:'anywhere'}}>{this.state.error}</pre></details><button className="primary" onClick={()=>window.location.reload()}>Tải lại giao diện</button></section></main>;
    return this.props.children;
  }
}
