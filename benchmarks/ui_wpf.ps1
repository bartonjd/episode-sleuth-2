param([Parameter(Mandatory)][string]$OutputFile)
$ErrorActionPreference = 'Stop'
Add-Type -AssemblyName PresentationFramework
[xml]$markup = @'
<Window xmlns="http://schemas.microsoft.com/winfx/2006/xaml/presentation" Title="EpisodeSleuth 2 - WPF prototype" Width="800" Height="600">
 <DockPanel Margin="12">
  <StackPanel DockPanel.Dock="Top" Orientation="Horizontal"><Label Content="Scan depth"/><TextBox Name="Depth" Text="12" MinWidth="64" AutomationProperties.Name="Scan depth"/></StackPanel>
  <StackPanel DockPanel.Dock="Bottom" Orientation="Horizontal"><TextBlock Name="Status" Text="Ready" Margin="3"/><Button Name="Start" Padding="12,2">Identify</Button><Button Name="Cancel" IsEnabled="False" Padding="12,2">Cancel</Button></StackPanel>
  <DataGrid Name="Results" AutoGenerateColumns="False" IsReadOnly="True" EnableRowVirtualization="True">
   <DataGrid.Columns><DataGridTextColumn Header="Candidate episode" Width="*" Binding="{Binding Title}"/><DataGridTextColumn Header="Status" Binding="{Binding Status}"/></DataGrid.Columns>
  </DataGrid>
 </DockPanel>
</Window>
'@
$window = [Windows.Markup.XamlReader]::Load([System.Xml.XmlNodeReader]::new($markup))
$results = $window.FindName('Results')
$depth = $window.FindName('Depth')
$start = $window.FindName('Start')
$cancel = $window.FindName('Cancel')
$status = $window.FindName('Status')
$results.ItemsSource = @(1..1000 | ForEach-Object { [pscustomobject]@{Title=('Long synthetic title '*8)+$_; Status='Review'} })
$start.Add_Click({ $status.Text='Processing'; $start.IsEnabled=$false; $cancel.IsEnabled=$true })
$cancel.Add_Click({ $status.Text='Cancelled'; $start.IsEnabled=$true; $cancel.IsEnabled=$false })
$window.Show()
try {
    $measurements = foreach ($size in @(@(800,600),@(1280,720),@(1920,1080),@(800,600))) {
        $window.Width=$size[0]
        $window.Height=$size[1]
        $window.UpdateLayout()
        $point=[Windows.Point]::new(0,0)
        $gridTop=$results.TranslatePoint($point,$window)
        $buttonTop=$cancel.TranslatePoint($point,$window)
        [pscustomobject]@{width=$window.ActualWidth; height=$window.ActualHeight; grid=$results.ActualHeight
            fits=($gridTop.Y+$results.ActualHeight -le $buttonTop.Y+1 -and $buttonTop.Y+$cancel.ActualHeight -le $window.ActualHeight)
            numeric=($depth.Text -eq '12' -and $depth.ActualWidth -ge 48)}
    }
    $click=[Windows.RoutedEventArgs]::new([Windows.Controls.Primitives.ButtonBase]::ClickEvent)
    $start.RaiseEvent($click)
    $window.Dispatcher.Invoke([action]{$cancel.RaiseEvent($click)},[Windows.Threading.DispatcherPriority]::Background)
    $scale=[Windows.Media.VisualTreeHelper]::GetDpi($window)
    $summary=@{layout=$measurements; rows=$results.Items.Count; state=$status.Text; scale=$scale.DpiScaleX}
    $summary | ConvertTo-Json -Depth 4 | Set-Content -LiteralPath $OutputFile
    if (($measurements | Where-Object {-not $_.fits -or -not $_.numeric}) -or $measurements[2].grid -le $measurements[0].grid -or $status.Text -ne 'Cancelled') {throw 'Layout or state check failed'}
} finally { $window.Close() }
